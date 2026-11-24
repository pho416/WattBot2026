"""Versioned paid-phase controls for the frozen Option C campaign.

The table screen pauses after real planners and contexts, before any native
answer request. Resuming verifies the exact same screen before continuing.
"""
from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from wattbot.common import file_hash
from wattbot.contracts import ContractError
from repro.full_development_evaluation import campaign_runner as campaign


class TableScreenFrozen(RuntimeError):
    pass


def _sha(value) -> str:
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True,
        separators=(",", ":")).encode()).hexdigest()


def _make_table_receipt(run: Path, contexts, prompt_records, traces):
    questions = campaign.read(run / "FRESH_COHORT_MANIFEST.json")["selected_questions"]
    by_trace = {row["question_id"]: row for row in traces}
    rows = []
    for q in questions:
        qid = q["id"]
        trace = by_trace[qid]
        audit = trace.get("table_candidate_audit", {})
        raw = audit.get("raw_table_candidates", [])
        structural = audit.get("structured_table_relations", [])
        visible = [snippet for snippet in contexts[qid]["F_P"].snippets
                   if (snippet.metadata or {}).get("attachment_type") in
                   ("verified_table_row_relation", "verified_table_visual_subrow")]
        bd_ids = {snippet.node_id for snippet in contexts[qid]["D_P"].snippets}
        f_decisions = trace.get("F_table_append", [])
        if visible:
            status = "VERIFIED_AND_EXPOSED"
        elif not raw:
            # This means no table candidate was found in the adapter's bounded
            # source search for these genuine planner contexts, not corpus-wide
            # proof that no relevant table exists.
            status = "NO_TABLE_OPPORTUNITY"
        elif not any(int(item.get("verified_partial_rows", 0)) > 0 or
                     int(item.get("verified_visual_groups", 0)) > 0 for item in structural):
            status = "VERIFICATION_FAILED"
        elif all(any(d.get("node_id") == rel.get("table_id") and
                     d.get("decision") == "omitted" for d in f_decisions)
                 for rel in structural):
            status = "TABLE_OPPORTUNITY_BUT_NOT_EXPOSED"
        else:
            status = "VERIFIED_BUT_REDUNDANT"
        rows.append({
            "question_id": qid,
            "status": status,
            "raw_candidate_count": len(raw),
            "raw_candidates": raw,
            "structured_relation_audit": structural,
            "verified_relation_node_ids": [s.node_id for s in visible],
            "verified_relation_document_ids": sorted({(s.metadata or {}).get("document_id", "") for s in visible}),
            "relation_ids_already_in_bd": sorted(set(s.node_id for s in visible) & bd_ids),
            "f_append_decisions": f_decisions,
            "planner_queries_sha256": _sha(trace["planner_queries"]),
            "context_identity": {
                # _build_contexts emits the frozen Stage 8F source-arm names.
                # Stage9 maps these to logical BD/BF only after this pre-answer
                # screen returns. Keep both identities explicit in the receipt.
                logical: next(r for r in prompt_records if r["question_id"] == qid and
                              r["arm"] == source_arm)["evidence_sha256"]
                for logical, source_arm in (("BD", "D_P"), ("BF", "F_P"))
            },
        })
    eligible = sorted(r["question_id"] for r in rows if r["raw_candidate_count"] > 0)
    seed = hashlib.sha256((campaign.FROZEN_QUESTION_SET_SHA256 + "stage8f_bf_table_opportunity_v1").encode()).hexdigest()
    # The selected diagnostic subset is based only on frozen cohort identity
    # and source/retrieval metadata, never on predictions or answer labels.
    ordered = sorted(eligible, key=lambda qid: hashlib.sha256((seed + qid).encode()).hexdigest())
    selected = ordered[:6]
    payload = {
        "schema": "option-c-real-planner-table-opportunity-v1",
        "run_id": campaign.read(run / "protocol.json")["run_id"],
        "cohort_manifest_sha256": file_hash(run / "FRESH_COHORT_MANIFEST.json"),
        "planner_freeze_sha256": file_hash(run / "PLANNER_FREEZE.json"),
        "source_trace_sha256": _sha(traces),
        "context_records_sha256": _sha(prompt_records),
        "context_artifact_sha256": file_hash(run / "actual_context_assembly" / "PROMPT_AND_EVIDENCE.jsonl"),
        "retrieval_trace_artifact_sha256": file_hash(run / "actual_context_assembly" / "RETRIEVAL_AND_SELECTION_TRACE.jsonl"),
        "selection_seed": seed,
        "eligible_pool_sorted": eligible,
        "selected_table_question_ids": selected,
        "questions": rows,
        "labels_read": False,
        "answers_generated": False,
        "corpus_wide_no_opportunity_claim": False,
    }
    payload["receipt_sha256"] = _sha(payload)
    return payload


def execute(run: Path, *, freeze_table_before_answers=False):
    run = run.resolve()
    executor = campaign.patch_executor(run)
    import repro.stage8f.native_multiarm_runner as stage8f
    original = stage8f._build_contexts

    async def screen(*args, **kwargs):
        contexts, prompts, traces = await original(*args, **kwargs)
        receipt = _make_table_receipt(run, contexts, prompts, traces)
        path = run / "TABLE_OPPORTUNITY_AUDIT.json"
        if path.exists():
            old = campaign.read(path)
            if old != receipt:
                raise ContractError("Real-planner table opportunity receipt changed on resume")
        else:
            campaign.write_once(path, receipt)
        campaign.write_once(run / "TABLE_SCREEN_FREEZE.json", {
            "run_id": receipt["run_id"], "receipt_sha256": file_hash(path),
            "selected_table_question_ids": receipt["selected_table_question_ids"],
            "eligible_pool_sorted": receipt["eligible_pool_sorted"],
            "planner_freeze_sha256": receipt["planner_freeze_sha256"],
            "answers_generated": False, "labels_read": False,
        })
        if freeze_table_before_answers:
            raise TableScreenFrozen("Table opportunities frozen before native answer dispatch")
        return contexts, prompts, traces

    stage8f._build_contexts = screen
    try:
        return asyncio.run(executor.execute(run))
    finally:
        stage8f._build_contexts = original


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("freeze-table", "execute"))
    parser.add_argument("--run-dir", type=Path, required=True)
    args = parser.parse_args()
    if args.action == "freeze-table":
        try:
            execute(args.run_dir, freeze_table_before_answers=True)
        except TableScreenFrozen as exc:
            print(json.dumps({"status": "TABLE_OPPORTUNITY_FROZEN_BEFORE_ANSWERS",
                "message": str(exc), "table_receipt": str(args.run_dir / "TABLE_OPPORTUNITY_AUDIT.json"),
                "provider_answer_calls": 0, "labels_read": False}, indent=2))
            return
        raise ContractError("Expected pre-answer table-screen stop did not occur")
    result = execute(args.run_dir)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"{type(exc).__name__}: {exc}", file=sys.stderr)
        raise SystemExit(2)
