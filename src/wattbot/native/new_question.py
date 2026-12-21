"""Stage 11A Mode B: new-question BD_C2 native preparation (dry run, zero provider calls).

For each input question with authorized/frozen (or explicitly mock) planner queries:
real BD retrieval (local Jina dense + bounded BM25 + source completion via the
unchanged Stage 8F ``_build_contexts``) -> Stage 9 native BD body (same recipe as
``src/wattbot/native/bd_executor.py``) -> authenticated C2 recovery -> BD_C2 body
-> request/provenance receipt. Outbound network connections are blocked and
counted; paid dispatch is disabled.

Input JSON: {"questions": [{"id", "question", "answer_unit", "queries", "query_source"}
                           | {"frozen_planner": {"campaign": <dir>, "question_id": <id>}}]}
Optional per-item ``expect`` hashes are verified (used for fidelity cross-checks only).
"""
from __future__ import annotations

import argparse
import asyncio
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import shutil
import socket
import sqlite3
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from wattbot.common import atomic_json, file_hash  # noqa: E402
from wattbot.contracts import ContractError, Question  # noqa: E402

CAMPAIGN = ROOT / "outputs/research/full_development_evaluation/paid_runs/option_c_6e7b8f003a29"
REFERENCE = ROOT / "outputs/research/linux_migration_20261115/upstream/kohaku"
INDEX = ROOT / "outputs/research/backbone_duel_20261114/kohaku_index"
V13 = ROOT / "outputs/research/stage8d_hybrid_evidence/offline_run_20261121_v13"
OUT_ROOT = ROOT / "outputs/research/stage11a_bd_c2_native"
MODEL = "deepseek/deepseek-v4.1-flash-1017"
MAX_OUTPUT = 4096


LOOPBACK = {"127.0.0.1", "::1", "localhost"}


class NetworkGuard:
    """Block and count every non-loopback socket connection for the dry run.

    Loopback is allowed only because asyncio's Windows event loop builds its
    self-pipe from a 127.0.0.1 socketpair.
    """

    def __init__(self):
        self.attempts: list[str] = []

    def __enter__(self):
        self._connect, self._create = socket.socket.connect, socket.create_connection
        guard, original = self, self._connect

        def connect(sock, address):
            if isinstance(address, tuple) and address and address[0] in LOOPBACK:
                return original(sock, address)
            guard.attempts.append(repr(address))
            raise ContractError(f"Stage 11A dry run blocked network connection to {address!r}")

        def create_connection(address, *args, **kwargs):
            guard.attempts.append(repr(address))
            raise ContractError(f"Stage 11A dry run blocked network connection to {address!r}")
        socket.socket.connect, socket.create_connection = connect, create_connection
        return self

    def __exit__(self, *exc):
        socket.socket.connect, socket.create_connection = self._connect, self._create
        return False


def read(path: Path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def resolve_item(item: dict) -> dict:
    if "frozen_planner" not in item:
        if not item.get("queries") or item["queries"][0].strip() != item["question"].strip():
            raise ContractError("Planner queries must be non-empty and start with the original question")
        return dict(item)
    ref = item["frozen_planner"]
    campaign = (ROOT / ref["campaign"]).resolve()
    freeze, cohort = read(campaign / "PLANNER_FREEZE.json"), read(campaign / "FRESH_COHORT_MANIFEST.json")
    plan = next(p for p in freeze["plans"] if p["question_id"] == ref["question_id"])
    q = next(q for q in cohort["selected_questions"] if q["id"] == ref["question_id"])
    if plan["question_sha256"] != hashlib.sha256(q["question"].encode()).hexdigest() or freeze.get("labels_read"):
        raise ContractError("Frozen planner identity mismatch")
    return {"id": q["id"], "question": q["question"], "answer_unit": q["answer_unit"],
            "queries": plan["queries"], "query_source": "FROZEN_PLANNER:" + str(ref["campaign"]),
            "planner_freeze_sha256": file_hash(campaign / "PLANNER_FREEZE.json"), "expect": item.get("expect", {})}


async def prepare(items: list[dict], output: Path) -> dict:
    from wattbot.native.production_run import configure_native_environment
    configure_native_environment(ROOT)
    from wattbot.native.ab_runner import authenticated_native_embedder, configure_authenticated_jina_cache
    configure_authenticated_jina_cache(ROOT)
    sys.path.insert(0, str(REFERENCE / "src"))
    from kohakurag.datastore import KVaultNodeStore
    from kohakurag.pipeline import RAGPipeline
    import wattbot.native.multiarm as s8f
    import wattbot.native.offline_replay as s8d
    from wattbot.corpus.store import Corpus
    from wattbot.native.kohaku_live import NATIVE_ANSWER_CONTRACT_CLARITY_V1 as CONTRACT, render_native_prompt, upstream
    from wattbot.generation.openrouter_resume import WaferLimit
    from wattbot.evidence import c2_requests as c2

    protocol = read(CAMPAIGN / "protocol.json")  # frozen model/limits/index pins only
    limits = WaferLimit(**protocol["limits"])
    module = upstream(REFERENCE)
    base_system = module.ANSWER_SYSTEM_PROMPT
    embedder = authenticated_native_embedder(ROOT)
    if embedder.dimension != 1024:
        raise ContractError("Jina/KVault dimension mismatch")
    tmp = Path(tempfile.mkdtemp(prefix="stage11a-index-"))
    try:
        db = tmp / "native.db"
        shutil.copyfile(INDEX / "native.db", db)
        if file_hash(db) != protocol["index_sha256"]["native_db"]:
            raise ContractError("Read-only KVault working copy hash mismatch")
        store = KVaultNodeStore(db, dimensions=1024)

        class OfflineChat:
            async def complete(self, *args, **kwargs):
                raise ContractError("Offline BD_C2 preparation attempted generation")

        class NoPlanner:  # replaced per question by _build_contexts' FrozenPlanner
            async def plan(self, question):
                raise ContractError("Planner model call attempted")

        pipe = RAGPipeline(store=store, embedder=embedder, chat_model=OfflineChat(), planner=NoPlanner(),
                           top_k=16, deduplicate_retrieval=True, rerank_strategy="frequency", parent_depth=1,
                           child_depth=0, snippet_dedup="none", bm25_top_k=0)
        corpus = Corpus.load(ROOT)
        auth = s8d.SourceAuthenticator(corpus, ROOT)
        questions = [Question(i["id"], i["question"], i["answer_unit"]) for i in items]
        plans = [{"question_id": i["id"], "queries": list(i["queries"])} for i in items]
        module.ANSWER_SYSTEM_PROMPT = base_system + "\n\nTask serialization contract: " + CONTRACT
        fts = sqlite3.connect(f"file:{(V13 / 'authenticated_kohaku_nodes_fts5.sqlite').as_posix()}?mode=ro", uri=True)
        started = time.perf_counter()
        contexts, traces, bd_failures = {}, [], {}
        try:
            # One question per call: an oversize/invalid BD request fails closed
            # for that question only (Stage 8F raises inside WaferLimit.request).
            for q, plan in zip(questions, plans):
                ctx_dir = output / "context_assembly" / q.id
                ctx_dir.mkdir(parents=True)
                try:
                    built, _records, trace = await s8f._build_contexts(
                        ctx_dir, None, [q], [plan], ROOT, module, pipe, store, fts, corpus, auth, limits)
                    contexts.update(built)
                    traces.extend(trace)
                except ContractError as error:
                    bd_failures[q.id] = f"{type(error).__name__}: {error}"
        finally:
            fts.close()
            module.ANSWER_SYSTEM_PROMPT = base_system
        retrieval_seconds = time.perf_counter() - started
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    parsed, sources = c2.load_authenticated_corpus(ROOT)
    rows, requests = [], []
    for item, q in zip(items, questions):
        if q.id in bd_failures:
            rows.append({"question_id": q.id, "question": q.question, "answer_unit": q.answer_unit,
                         "query_source": item.get("query_source"), "status": "BD_FAILED_CLOSED",
                         "error": bd_failures[q.id], "expect": item.get("expect", {}),
                         "checks": {}, "passed": False})
            continue
        retrieval = contexts[q.id]["D_P"]
        system, prompt, _ = render_native_prompt(module, q, retrieval, task_contract=CONTRACT)
        bd_body, _ = limits.request({"model": MODEL, "messages": [{"role": "system", "content": system},
                                     {"role": "user", "content": prompt}], "temperature": 0,
                                     "reasoning": {"enabled": False}, "max_tokens": MAX_OUTPUT,
                                     "provider": {"max_price": {"request": "0"}}})
        node_ids = [s.node_id for s in retrieval.snippets]
        same_bd, _ = c2.prepare_native_arm_request("BD", bd_body)
        body, receipt = c2.prepare_native_arm_request(
            c2.ARM, bd_body, root=ROOT, parsed=parsed, sources=sources, node_ids=node_ids, task_contract=CONTRACT)
        again, again_receipt = c2.prepare_native_arm_request(
            c2.ARM, deepcopy(bd_body), root=ROOT, parsed=parsed, sources=sources, node_ids=node_ids,
            task_contract=CONTRACT)
        try:
            c2.dispatch_bd_c2_native(body)
            dispatch = "ENABLED"
        except ContractError as error:
            dispatch = "DISABLED: " + str(error)
        expect = item.get("expect", {})
        checks = {
            "bd_arm_unchanged_when_c2_disabled": same_bd is bd_body,
            "deterministic_repeat": c2.hash_bytes(again) == c2.hash_bytes(body) and again_receipt == receipt,
            "budget_path_idempotent": limits.request(deepcopy(body))[0] == body,
            "stage9_system_contract": system == base_system + "\n\nTask serialization contract: " + CONTRACT,
            "baseline_evidence_preserved": receipt["baseline_evidence_preserved"],
            "answer_contract_preserved": receipt["answer_contract_preserved"],
            "wire_within_256000": receipt["recovered"]["wire_bytes"] <= c2.MAX_REQUEST_BYTES,
            "paid_dispatch_disabled": dispatch.startswith("DISABLED"),
        }
        if "bd_ledger_sha256" in expect:
            checks["bd_matches_archived_physical_request"] = receipt["baseline"]["ledger_request_sha256"] == expect["bd_ledger_sha256"]
        if "bd_c2_stage10a_sha256" in expect:
            checks["bd_c2_matches_stage10a"] = receipt["recovered"]["stage10a_request_sha256"] == expect["bd_c2_stage10a_sha256"]
        rows.append({"question_id": q.id, "status": "PREPARED", "question": q.question,
                     "answer_unit": q.answer_unit, "expect": expect,
                     "planner_queries": plans[[p["question_id"] for p in plans].index(q.id)]["queries"],
                     "query_source": item.get("query_source"),
                     "planner_freeze_sha256": item.get("planner_freeze_sha256"),
                     "bd_node_ids": node_ids, "baseline": receipt["baseline"], "recovered": receipt["recovered"],
                     "accounting_bytes": receipt["accounting_bytes"], "wire_growth_bytes": receipt["wire_growth_bytes"],
                     "selected_source_spans": receipt["selected_source_spans"], "c2_selection": receipt["c2_selection"],
                     "packing_audit": receipt["packing"]["audit"], "dispatch": dispatch, "checks": checks,
                     "passed": all(checks.values())})
        requests.append({"question_id": q.id, "arm": c2.ARM, "native_request": body})
    return {"rows": rows, "requests": requests, "traces": traces, "retrieval_seconds": retrieval_seconds}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=OUT_ROOT / "new_question_dryrun")
    args = parser.parse_args()
    output = args.output.resolve()
    if not output.is_relative_to(OUT_ROOT.resolve()):
        raise ContractError("Output must be inside outputs/research/stage11a_bd_c2_native/")
    if output.exists():
        raise ContractError(f"Output already exists; never overwrite: {output}")
    items = [resolve_item(i) for i in read(args.input)["questions"]]
    if len({i["id"] for i in items}) != len(items):
        raise ContractError("Duplicate question IDs in input")
    candidate_before = file_hash(ROOT / "configs/inference/candidate.json")
    (output / "context_assembly").mkdir(parents=True)
    with NetworkGuard() as guard:
        result = asyncio.run(prepare(items, output))
    rows = result["rows"]
    # Pass: zero network; every prepared request passes its checks; every
    # cross-check item (with expected hashes) is prepared and matches; at least
    # one genuinely new question is prepared. Other BD fail-closed rows are
    # reported, not hidden.
    passed = (not guard.attempts
              and all(r["passed"] for r in rows if r["status"] == "PREPARED")
              and all(r["passed"] for r in rows if r["expect"])
              and any(r["passed"] and not r["expect"] for r in rows))
    (output / "BD_C2_NATIVE_REQUESTS.jsonl").write_bytes("".join(
        json.dumps(r, ensure_ascii=False) + "\n" for r in result["requests"]).encode("utf-8"))
    receipt = {"schema": "wattbot-stage11a-new-question-dryrun-v1",
               "status": "STAGE11A_NEW_QUESTION_DRYRUN_PASS" if passed else "STAGE11A_BLOCKED",
               "input_sha256": file_hash(args.input), "questions": result["rows"],
               "retrieval_and_assembly_seconds": result["retrieval_seconds"],
               "network_connection_attempts": guard.attempts, "provider_calls": 0, "planner_calls": 0,
               "answer_calls": 0, "proof_calls": 0, "labels_read": 0,
               "candidate_json_unchanged": file_hash(ROOT / "configs/inference/candidate.json") == candidate_before,
               "requests_sha256": file_hash(output / "BD_C2_NATIVE_REQUESTS.jsonl")}
    atomic_json(output / "NEW_QUESTION_RECEIPT.json", receipt)
    print(json.dumps({"status": receipt["status"], "network_connection_attempts": guard.attempts,
                      "questions": [{k: r[k] for k in ("question_id", "status", "checks")}
                                    | ({"selected_source_spans": r["selected_source_spans"],
                                        "bd_wire_bytes": r["baseline"]["wire_bytes"],
                                        "bd_c2_wire_bytes": r["recovered"]["wire_bytes"]}
                                       if r["status"] == "PREPARED" else {"error": r["error"]})
                                    for r in rows]}, indent=2, ensure_ascii=False))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
