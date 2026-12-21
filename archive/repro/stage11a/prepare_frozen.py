"""Stage 11A Mode A: offline frozen BD_C2 replay + 24-request identity gate.

Loads the 24 archived physical BD requests of campaign option_c_6e7b8f003a29,
applies the BD_C2 challenger, and compares every result with the authoritative
Stage 10A final_replay/c2_current snapshot. Zero planner/answer/proof/provider
calls; no labels; never overwrites an existing output directory.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from wattbot.common import atomic_json, digest, file_hash  # noqa: E402
from wattbot.contracts import ContractError  # noqa: E402
from wattbot.native.kohaku_live import NATIVE_ANSWER_CONTRACT_CLARITY_V1  # noqa: E402
from wattbot.evidence import c2_requests as c2  # noqa: E402

CAMPAIGN_ID = "option_c_6e7b8f003a29"
CAMPAIGN = ROOT / "outputs/research/full_development_evaluation/paid_runs" / CAMPAIGN_ID
ARCHIVED_REQUESTS = ROOT / "outputs/research/backbone_api_budget/allocations" / ("canonical_" + CAMPAIGN_ID)
REPLAY = ROOT / "outputs/research/stage10a_mechanism_selection/final_replay"
C2_DIR = REPLAY / "c2_current"
OUT_ROOT = ROOT / "outputs/research/stage11a_bd_c2_native"
DEFAULT_OUTPUT = OUT_ROOT / "frozen_replay"


def load(path: Path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def csv_rows(path: Path) -> list[dict[str, str]]:
    csv.field_size_limit(100_000_000)
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def verify_stage10a_authority() -> dict:
    """Completion receipt -> builder receipt -> c2_current files, plus code pins."""
    completion = load(REPLAY / "COMPLETION_RECEIPT.json")
    c0 = load(REPLAY / "C0_HASH_VALIDATION.json")
    if (completion.get("status") != "STAGE10A_MECHANISM_DECIDED"
            or completion.get("decision") != "KEEP_STAGE10A"
            or completion.get("c0_hashes_validated") != 24
            or completion.get("c2_regenerated_rows_matching_current") != 24
            or completion.get("provider_calls") != 0
            or c0.get("status") != "PASS" or c0.get("prompt_hash_matches") != 24):
        raise ContractError("Final authoritative Stage 10A integrity gate is not PASS")
    for name, expected in completion["deliverables_sha256"].items():
        if file_hash(REPLAY / name) != expected:
            raise ContractError(f"Stage 10A deliverable hash changed: {name}")
    builder_text = (REPLAY / "BUILDER_REPLAY_RECEIPT.json").read_text(encoding="utf-8-sig")
    snapshot = {}
    for name in ("EVIDENCE_COVERAGE_COMPARISON.csv", "SOURCE_SPAN_CANDIDATES.jsonl"):
        pinned = re.findall(r'"c2_current/' + re.escape(name) + r'":\s*"([0-9a-f]{64})"', builder_text)
        actual = file_hash(C2_DIR / name)
        if not pinned or set(pinned) != {actual}:
            raise ContractError(f"C2 snapshot drift: {name}")
        snapshot["c2_current/" + name] = actual
    drift = [p for p, h in completion["source_code_sha256"].items() if file_hash(ROOT / p) != h]
    if drift:
        raise ContractError(f"Stage 10A pinned source code drifted: {drift}")
    return {"completion_receipt_sha256": file_hash(REPLAY / "COMPLETION_RECEIPT.json"),
            "builder_receipt_sha256": file_hash(REPLAY / "BUILDER_REPLAY_RECEIPT.json"),
            "snapshot_sha256": snapshot,
            "pinned_source_code_unchanged": sorted(completion["source_code_sha256"])}


def _checks(qid, attempt, body, recorded, expected, frozen_selected, result, receipt, wire_receipt):
    expected_spans = json.loads(expected["recovered_source_pages"])
    prompt = body["messages"][1]["content"]
    recovered_prompt = result["messages"][1]["content"]
    span_text = {r["source_span_id"]: r.get("original_text", "") for r in frozen_selected}
    checks = {
        "physical_bd_ledger_hash": digest(body) == attempt["request_hash"],
        "physical_bd_live_wire_bytes": len(c2.wire_bytes(body)) == recorded,
        "baseline_stage10a_hash": receipt["baseline"]["stage10a_request_sha256"] == expected["baseline_request_sha256"],
        "baseline_user_hash": receipt["baseline_user_sha256"] == expected["baseline_user_sha256"],
        "recovered_stage10a_hash": receipt["recovered"]["stage10a_request_sha256"] == expected["recovered_request_sha256"],
        "recovered_user_hash": receipt["recovered_user_sha256"] == expected["recovered_user_sha256"],
        "recovered_prompt_bytes": recovered_prompt == expected["recovered_user_prompt"],
        "stage10a_accounting_bytes": (receipt["accounting_bytes"]["baseline"] == int(expected["baseline_request_bytes"])
                                      and receipt["accounting_bytes"]["recovered"] == int(expected["recovered_request_bytes"])),
        "source_spans": receipt["selected_source_spans"] == expected_spans,
        "span_candidate_records": (
            [r["source_span_id"] for r in frozen_selected] == [s["source_span_id"] for s in expected_spans]
            and all(r["source_sha256"] == s["source_sha256"] and r["text_sha256"] == s["text_sha256"]
                    for r, s in zip(frozen_selected, expected_spans))
            and all(hashlib.sha256(span_text[s["source_span_id"]].encode("utf-8")).hexdigest() == s["text_sha256"]
                    for s in expected_spans)),
        "baseline_evidence_preserved": receipt["baseline_evidence_preserved"] and recovered_prompt.startswith(
            prompt.split(c2.ANSWER_CONTRACT_MARKER, 1)[0]),
        "answer_contract_preserved": receipt["answer_contract_preserved"],
        "system_and_metadata_unchanged": (result["messages"][0] == body["messages"][0]
                                          and {k: v for k, v in result.items() if k != "messages"}
                                          == {k: v for k, v in body.items() if k != "messages"}),
        "wire_within_256000": receipt["recovered"]["wire_bytes"] <= c2.MAX_REQUEST_BYTES,
        "supplement_within_10000": receipt["accounting_bytes"]["recovered"] - receipt["accounting_bytes"]["baseline"]
        <= c2.SUPPLEMENTAL_BYTES and receipt["wire_growth_bytes"] <= c2.SUPPLEMENTAL_BYTES,
        "at_most_2_spans": len(receipt["selected_source_spans"]) <= c2.MAX_SOURCE_SPANS,
        "no_duplicate_exact_spans": (
            len({s["source_span_id"] for s in expected_spans}) == len(expected_spans)
            and all(re.sub(r"\s+", " ", span_text[s["source_span_id"]]).strip().casefold()
                    not in re.sub(r"\s+", " ", prompt).casefold() for s in expected_spans)
            and all(recovered_prompt.count(span_text[s["source_span_id"]].rstrip()) == 1 for s in expected_spans)),
        # Mode B (full serialized request) accounting must pick the same spans.
        "full_wire_accounting_same_selection": wire_receipt["selected_source_spans"] == receipt["selected_source_spans"],
    }
    return checks


def replay() -> dict:
    authority = verify_stage10a_authority()
    ledger = load(CAMPAIGN / "BUDGET_LEDGER.json")
    attempts = {a["question_id"]: a for a in ledger["physical_attempts"]
                if a.get("candidate") == CAMPAIGN_ID + "_BD" and a.get("status") == "completed"}
    expected_rows = {r["question_id"]: r for r in csv_rows(C2_DIR / "EVIDENCE_COVERAGE_COMPARISON.csv")}
    if len(attempts) != 24 or set(attempts) != set(expected_rows):
        raise ContractError("24 frozen physical BD attempts and 24 C2 rows are required")
    sizes = {(r["question_id"], r["arm"]): int(r["request_bytes"])
             for r in csv_rows(CAMPAIGN / "REQUEST_SIZE_AUDIT_LIVE.csv")}
    live_bd = {r["question_id"]: r for r in load(CAMPAIGN / "PROMPT_AND_EVIDENCE_LIVE.jsonl")["records"]
               if r["arm"] == "BD"}
    frozen_selected: dict[str, list] = {}
    for line in (C2_DIR / "SOURCE_SPAN_CANDIDATES.jsonl").read_text(encoding="utf-8").splitlines():
        if line.strip() and (row := json.loads(line)).get("selected") is True:
            frozen_selected.setdefault(row["question_id"], []).append(row)

    bodies = {qid: load(ARCHIVED_REQUESTS / f"request-{int(a['number']):04d}.json") for qid, a in attempts.items()}
    needed = set().union(*(c2.REF_ID.findall(b["messages"][1]["content"]) for b in bodies.values()))
    parsed, sources = c2.load_authenticated_corpus(ROOT, needed)
    cache: dict = {}
    records, requests, mismatches = [], [], []
    for qid in sorted(attempts):
        attempt, body, expected = attempts[qid], bodies[qid], expected_rows[qid]
        recorded = sizes[(qid, "BD")]
        common = dict(root=ROOT, parsed=parsed, sources=sources, node_ids=live_bd[qid].get("node_ids", []),
                      task_contract=NATIVE_ANSWER_CONTRACT_CLARITY_V1, span_cache=cache)
        result, receipt = c2.prepare_native_arm_request(c2.ARM, body, recorded_wire_bytes=recorded, **common)
        _, wire_receipt = c2.prepare_native_arm_request(c2.ARM, body, **common)
        checks = _checks(qid, attempt, body, recorded, expected, frozen_selected.get(qid, []),
                         result, receipt, wire_receipt)
        failed = sorted(k for k, ok in checks.items() if not ok)
        if failed:
            expected_body = json.loads(json.dumps(result))
            expected_body["messages"][1]["content"] = expected["recovered_user_prompt"]
            mismatches.append({
                "question_id": qid,
                "expected_request_hash": expected["recovered_request_sha256"],
                "actual_request_hash": receipt["recovered"]["stage10a_request_sha256"],
                "first_serialized_difference": c2.first_serialized_difference(
                    c2.hash_bytes(expected_body), c2.hash_bytes(result)),
                "expected_source_spans": json.loads(expected["recovered_source_pages"]),
                "actual_source_spans": receipt["selected_source_spans"],
                "root_cause": "failed checks: " + ", ".join(failed)})
        records.append({
            "question_id": qid, "physical_bd_attempt": attempt["number"],
            "physical_bd_ledger_sha256": attempt["request_hash"],
            "baseline": receipt["baseline"], "recovered": receipt["recovered"],
            "stage10a_accounting_bytes": receipt["accounting_bytes"],
            "full_wire_accounting_bytes": wire_receipt["accounting_bytes"],
            "wire_growth_bytes": receipt["wire_growth_bytes"],
            "changed": receipt["baseline"]["stage10a_request_sha256"] != receipt["recovered"]["stage10a_request_sha256"],
            "selected_source_spans": receipt["selected_source_spans"],
            "system_sha256": receipt["system_sha256"], "c2_selection": receipt["c2_selection"],
            "checks": checks, "match": not failed})
        requests.append({"question_id": qid, "arm": c2.ARM, "native_request": result})
    expected_changed = sorted(q for q, r in expected_rows.items() if json.loads(r["recovered_span_ids"]))
    changed = [r["question_id"] for r in records if r["changed"]]
    if changed != expected_changed:
        mismatches.append({"question_id": "*", "root_cause": f"changed set {changed} != snapshot {expected_changed}"})
    return {"authority": authority, "records": records, "requests": requests, "mismatches": mismatches,
            "changed_requests": changed, "snapshot_changed_requests": expected_changed}


def serialize_requests(requests) -> bytes:
    return "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in requests).encode("utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--check-only", action="store_true", help="run the gate without writing artifacts")
    args = parser.parse_args()
    output = args.output.resolve()
    if not output.is_relative_to(OUT_ROOT.resolve()):
        raise ContractError("Output must be inside outputs/research/stage11a_bd_c2_native/")
    if output.exists() and not args.check_only:
        raise ContractError(f"Output already exists; never overwrite a frozen run: {output}")

    first, second = replay(), replay()
    first_bytes, second_bytes = serialize_requests(first["requests"]), serialize_requests(second["requests"])
    deterministic = first_bytes == second_bytes and json.dumps(first["records"]) == json.dumps(second["records"])
    passed = not first["mismatches"] and deterministic and len(first["records"]) == 24
    status = "STAGE11A_FROZEN_REPLAY_PASS" if passed else "STAGE11A_BLOCKED"
    document = {
        "schema": "wattbot-stage11a-frozen-replay-v1", "status": status, "campaign": CAMPAIGN_ID,
        "scope": "offline native request assembly only",
        "questions": len(first["records"]),
        "matched": sum(r["match"] for r in first["records"]),
        "mismatches": first["mismatches"],
        "changed_requests": first["changed_requests"],
        "snapshot_changed_requests": first["snapshot_changed_requests"],
        "deterministic_repeat": deterministic,
        "requests_sha256": hashlib.sha256(first_bytes).hexdigest(),
        "max_recovered_wire_bytes": max(r["recovered"]["wire_bytes"] for r in first["records"]),
        "authority": first["authority"],
        "provider_calls": 0, "planner_calls": 0, "answer_calls": 0, "proof_calls": 0, "labels_read": 0,
        "records": first["records"],
    }
    if args.check_only:
        print(json.dumps({"status": status, "matched": document["matched"], "mismatches": document["mismatches"],
                          "deterministic_repeat": deterministic, "changed_requests": document["changed_requests"]},
                         indent=2, ensure_ascii=False))
        return 0 if passed else 1
    output.mkdir(parents=True)
    (output / "BD_C2_NATIVE_REQUESTS.jsonl").write_bytes(first_bytes)
    atomic_json(output / "FROZEN_REPLAY_RECEIPT.json", document)
    print(json.dumps({k: document[k] for k in ("status", "questions", "matched", "changed_requests",
                      "deterministic_repeat", "max_recovered_wire_bytes", "mismatches", "provider_calls")},
                     indent=2, ensure_ascii=False))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
