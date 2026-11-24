"""Phase 3: offline request construction for every candidate on registry failure questions.

Builds A (canonical native, no Stage 9 contract), B (Stage 9 contract, dense context),
BD (Stage 8F D_P), BF (Stage 8F F_P), BD_C2 (Stage 11A) and BD_C2_V (Stage 10B figure
sidecar) using the unchanged production-equivalent recipe of repro/stage9_b_bd_bf_executor.py.
Local Jina + KVault + FTS only; non-loopback network blocked and counted. No labels read.
"""
from __future__ import annotations

import asyncio
from copy import deepcopy
import csv
import gzip
import hashlib
import json
from pathlib import Path
import shutil
import sqlite3
import sys
import tempfile
import time
import traceback

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from repro.stage11a.prepare_new_question import (  # noqa: E402
    CAMPAIGN, INDEX, MAX_OUTPUT, MODEL, NetworkGuard, REFERENCE, V13, read)
from wattbot.common import digest, file_hash  # noqa: E402
from wattbot.contracts import ContractError, Question  # noqa: E402

R = ROOT / "outputs/research"
OUT = R / "failure_candidate_comparison"
REQ = OUT / "requests"
CANDIDATES = ("A", "B", "BD", "BF", "BD_C2", "BD_C2_V")
PLAN_SOURCES = {
    "option_c_B_BD_BF": R / "full_development_evaluation/paid_runs/option_c_6e7b8f003a29",
    "option_c_proof_phase": R / "full_development_evaluation/paid_runs/option_c_6e7b8f003a29",
    "stage9_B_BD_BF": R / "stage9_b_bd_bf_native/stage9_b_bd_bf_253cc83f_666bd47f",
    "stage8f_multiarm": R / "native_multiarm_fresh_cohort/run_20261121T211524Z_multiarm_9539c7dc",
    "stage8d_A_vs_DP": R / "native_ab_a_vs_d/run_20261121T202047Z_final_b78a5c5b",
}
# Cohorts whose physical requests used this exact Stage 9 executor recipe (B/BD/BF).
LEDGERS = {
    "option_c_B_BD_BF": (R / "full_development_evaluation/paid_runs/option_c_6e7b8f003a29/BUDGET_LEDGER.json",
                         "option_c_6e7b8f003a29"),
}


def question_inputs():
    """Question text and answer_unit (model inputs, not labels) from cohort manifests / test-time fields."""
    text = {}
    import glob
    for path in sorted(glob.glob(str(R / "**/FRESH_COHORT_MANIFEST.json"), recursive=True)):
        try:
            for q in json.loads(Path(path).read_text(encoding="utf-8-sig")).get("selected_questions", []):
                text.setdefault(q["id"], (q["question"], q["answer_unit"]))
        except Exception:
            continue
    with (ROOT / "data/raw/train_QA.csv").open(encoding="utf-8-sig", newline="") as handle:
        for row in csv.DictReader(handle):  # only the input columns are retained
            text.setdefault(row["id"], (row["question"], row["answer_unit"]))
    return text


def plan_for(qid, question, experiments):
    for exp in experiments:
        src = PLAN_SOURCES.get(exp)
        if src and (src / "PLANNER_FREEZE.json").is_file():
            freeze = read(src / "PLANNER_FREEZE.json")
            plan = next((p for p in freeze["plans"] if p["question_id"] == qid), None)
            if plan and plan["question_sha256"] == hashlib.sha256(question.encode()).hexdigest():
                return list(plan["queries"]), f"FROZEN_PLANNER:{src.relative_to(ROOT)}"
        if src and (src / "planner" / f"{qid}.json").is_file():
            plan = read(src / "planner" / f"{qid}.json")
            if plan.get("question_sha256") == hashlib.sha256(question.encode()).hexdigest():
                return list(plan["queries"]), f"FROZEN_PLANNER:{(src / 'planner').relative_to(ROOT)}"
    return [question], "MOCK_ORIGINAL_QUESTION"


def ledger_hashes():
    out = {}
    for exp, (path, run_id) in LEDGERS.items():
        for a in read(path)["physical_attempts"]:
            for arm in ("B", "BD", "BF"):
                if a.get("candidate") == f"{run_id}_{arm}" and a.get("status") == "completed":
                    out[(exp, a["question_id"], arm)] = a["request_hash"]
    return out


async def build(items):
    from wattbot.production_run import configure_native_environment
    configure_native_environment(ROOT)
    from repro.stage8f.native_ab_runner import authenticated_native_embedder, configure_authenticated_jina_cache
    configure_authenticated_jina_cache(ROOT)
    sys.path.insert(0, str(REFERENCE / "src"))
    from kohakurag.datastore import KVaultNodeStore
    from kohakurag.pipeline import RAGPipeline
    import repro.stage8f.native_multiarm_runner as s8f
    import repro.stage8d.run_offline as s8d
    from wattbot.corpus import Corpus
    from wattbot.kohaku_live import NATIVE_ANSWER_CONTRACT_CLARITY_V1 as CONTRACT, render_native_prompt, upstream
    from wattbot.openrouter_resume import WaferLimit
    from wattbot import native_c2_challenger as c2
    from wattbot import figure_evidence as fe

    protocol = read(CAMPAIGN / "protocol.json")
    limits = WaferLimit(**protocol["limits"])
    module = upstream(REFERENCE)
    base_system = module.ANSWER_SYSTEM_PROMPT
    embedder = authenticated_native_embedder(ROOT)
    tmp = Path(tempfile.mkdtemp(prefix="fcc-index-"))
    parsed, sources = c2.load_authenticated_corpus(ROOT)
    ledger = ledger_hashes()
    records, bodies = [], []
    try:
        db = tmp / "native.db"
        shutil.copyfile(INDEX / "native.db", db)
        if file_hash(db) != protocol["index_sha256"]["native_db"]:
            raise ContractError("Read-only KVault working copy hash mismatch")
        store = KVaultNodeStore(db, dimensions=1024)

        class OfflineChat:
            async def complete(self, *a, **k):
                raise ContractError("Offline comparison attempted generation")

        class NoPlanner:
            async def plan(self, q):
                raise ContractError("Planner model call attempted")
        pipe = RAGPipeline(store=store, embedder=embedder, chat_model=OfflineChat(), planner=NoPlanner(), top_k=16,
                           deduplicate_retrieval=True, rerank_strategy="frequency", parent_depth=1, child_depth=0,
                           snippet_dedup="none", bm25_top_k=0)
        corpus = Corpus.load(ROOT)
        auth = s8d.SourceAuthenticator(corpus, ROOT)
        fts = sqlite3.connect(f"file:{(V13 / 'authenticated_kohaku_nodes_fts5.sqlite').as_posix()}?mode=ro", uri=True)
        try:
            for item in items:
                q = Question(item["question_id"], item["question"], item["answer_unit"])
                plan = {"question_id": q.id, "queries": item["queries"]}
                started = time.perf_counter()
                base = {"question_id": q.id, "query_source": item["query_source"], "experiments": item["experiments"]}
                try:
                    module.ANSWER_SYSTEM_PROMPT = base_system + "\n\nTask serialization contract: " + CONTRACT
                    ctx_dir = REQ / "context_assembly" / q.id
                    ctx_dir.mkdir(parents=True, exist_ok=False)
                    contexts, _, traces = await s8f._build_contexts(ctx_dir, None, [q], [plan], ROOT, module, pipe,
                                                                     store, fts, corpus, auth, limits)
                except Exception as error:
                    for cand in CANDIDATES:
                        records.append({**base, "candidate": cand, "status": "REQUEST_BUILD_FAILED",
                                        "error": f"{type(error).__name__}: {error}"})
                    continue
                finally:
                    module.ANSWER_SYSTEM_PROMPT = base_system
                ctx = contexts[q.id]

                def native(retrieval, contract):
                    system, prompt, _ = render_native_prompt(module, q, retrieval, task_contract=contract)
                    body, _ = limits.request({"model": MODEL, "messages": [{"role": "system", "content": system},
                                             {"role": "user", "content": prompt}], "temperature": 0,
                                             "reasoning": {"enabled": False}, "max_tokens": MAX_OUTPUT,
                                             "provider": {"max_price": {"request": "0"}}})
                    return body
                built = {}
                for cand, arm_ctx, contract in (("A", "A_native", ""), ("B", "A_native", CONTRACT),
                                                ("BD", "D_P", CONTRACT), ("BF", "F_P", CONTRACT)):
                    try:
                        built[cand] = (native(ctx[arm_ctx], contract), [s.node_id for s in ctx[arm_ctx].snippets], {})
                    except Exception as error:
                        built[cand] = (None, [], {"error": f"{type(error).__name__}: {error}"})
                bd_body, bd_nodes, _ = built["BD"]
                if bd_body is not None:
                    try:
                        c2_body, c2_receipt = c2.prepare_native_arm_request(
                            "BD_C2", bd_body, root=ROOT, parsed=parsed, sources=sources, node_ids=bd_nodes,
                            task_contract=CONTRACT)
                        built["BD_C2"] = (c2_body, bd_nodes, {"c2_spans": c2_receipt["selected_source_spans"],
                                                              "c2_eligible": c2_receipt["c2_selection"]["eligible_candidate_count"]})
                    except Exception as error:
                        built["BD_C2"] = (None, [], {"error": f"{type(error).__name__}: {error}"})
                if built.get("BD_C2", (None,))[0] is not None:
                    c2_body = built["BD_C2"][0]
                    try:
                        prompt = c2_body["messages"][1]["content"]
                        figs, collection = fe.collect_records(prompt, bd_nodes, root=ROOT, sources=sources)
                        chosen, audit = fe.select_record(q.question, q.answer_unit, figs)
                        extra = {"figure_decision": audit["decision"], "figure_reason": audit.get("reason"),
                                 "figure_candidates": audit["candidates"], "verified_figure_records": len(figs)}
                        if chosen is not None:
                            v_body, v_receipt = fe.insert_figure_evidence(
                                c2_body, chosen, manifest_sha256=sources[chosen.document_id]["source_sha256"],
                                title=parsed[chosen.document_id].get("metadata", {}).get("title"), task_contract=CONTRACT)
                            extra["figure_inserted"] = {"document_id": chosen.document_id,
                                                        "figure": chosen.figure_label, "panel": chosen.panel_title}
                        else:
                            v_body = deepcopy(c2_body)
                        built["BD_C2_V"] = (v_body, bd_nodes, extra)
                    except Exception as error:
                        built["BD_C2_V"] = (None, [], {"error": f"{type(error).__name__}: {error}"})
                for cand in CANDIDATES:
                    body, nodes, extra = built.get(cand, (None, [], {"error": "upstream candidate failed"}))
                    rec = {**base, "candidate": cand, **extra}
                    if body is None:
                        rec["status"] = "REQUEST_BUILD_FAILED"
                    else:
                        ident = c2.request_identity(body)
                        rec.update(status="BUILT", ledger_request_sha256=ident["ledger_request_sha256"],
                                   wire_bytes=ident["wire_bytes"], utf8_bytes=ident["utf8_bytes"],
                                   system_has_stage9_contract=CONTRACT in body["messages"][0]["content"],
                                   cited_documents=sorted(set(c2.REF_ID.findall(body["messages"][1]["content"]))),
                                   node_count=len(nodes), node_ids=nodes)
                        for exp in item["experiments"]:
                            archived = ledger.get((exp, q.id, cand))
                            if archived:
                                rec["archived_physical_request_sha256"] = archived
                                rec["matches_archived_physical_request"] = archived == ident["ledger_request_sha256"]
                        bodies.append({"question_id": q.id, "candidate": cand, "body": body})
                    records.append(rec)
                print(f"built {q.id} {item['query_source'][:24]} in {time.perf_counter() - started:.1f}s", flush=True)
        finally:
            fts.close()
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return records, bodies


def main() -> int:
    target = REQ / "CANDIDATE_REQUESTS.jsonl"
    if target.exists():
        raise SystemExit("Candidate requests already built; never overwrite")
    REQ.mkdir(parents=True, exist_ok=True)
    with (OUT / "HISTORICAL_FAILURE_REGISTRY.csv").open(encoding="utf-8", newline="") as handle:
        registry = list(csv.DictReader(handle))
    fail_q = {}
    for r in registry:
        if r["classification"].startswith("FAIL") or r["regression_vs_baseline"] == "True":
            fail_q.setdefault(r["question_id"], set()).add(r["experiment"])
    fail_q.setdefault("q496", set()).add("option_c_B_BD_BF")  # explicitly requested BF table case
    inputs = question_inputs()
    items = []
    for qid in sorted(fail_q):
        question, unit = inputs[qid]
        exps = sorted(fail_q[qid], key=lambda e: list(PLAN_SOURCES).index(e) if e in PLAN_SOURCES else 99)
        queries, source = plan_for(qid, question, exps)
        items.append({"question_id": qid, "question": question, "answer_unit": unit, "queries": queries,
                      "query_source": source, "experiments": exps})
    (REQ / "INPUT_ITEMS.json").write_text(json.dumps(items, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    candidate_before = file_hash(ROOT / "configs/inference/candidate.json")
    with NetworkGuard() as guard:
        records, bodies = asyncio.run(build(items))
    with target.open("w", encoding="utf-8") as handle:
        for rec in records:
            handle.write(json.dumps(rec, ensure_ascii=False) + "\n")
    with gzip.open(REQ / "CANDIDATE_REQUEST_BODIES.jsonl.gz", "wt", encoding="utf-8") as handle:
        for b in bodies:
            handle.write(json.dumps(b, ensure_ascii=False) + "\n")
    receipt = {"questions": len(items), "records": len(records), "network_connection_attempts": guard.attempts,
               "provider_calls": 0, "labels_read": 0,
               "candidate_json_unchanged": file_hash(ROOT / "configs/inference/candidate.json") == candidate_before,
               "query_sources": {i["question_id"]: i["query_source"] for i in items}}
    (REQ / "BUILD_RECEIPT.json").write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: receipt[k] for k in ("questions", "records", "network_connection_attempts",
                                              "candidate_json_unchanged")}))
    return 0 if not guard.attempts else 1


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception:
        traceback.print_exc()
        raise SystemExit(2)
