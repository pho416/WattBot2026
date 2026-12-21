"""WP3 & WP6 (Revised) — Oracle Evidence Preparation & Minimal Diagnostic Evaluation Manifest.

100% offline ($0.00 paid API calls), uses exposed development materials only (zero-touch 15 untouched).
Revisions per authorization:
- Adds fresh O0_fresh controls for every question receiving new oracle treatments (O1/O2/O3) to control generation variance.
- Keeps O2 and O3 source evidence strictly identical where applicable (q009, q029, q156, q221), isolating explicit relationships.
- Treats q410 separately (visual evidence limitation, 0 paid calls) and q052 separately (precision ambiguity, 0 paid calls).
- Preserves exact source provenance and avoids gold-derived reasoning or solutions.
- Recalculates exact unique request counts, conservative reservations, and sequential peak before dispatch.
"""
from __future__ import annotations

import copy
import csv
import gzip
import json
import sqlite3
import sys
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from wattbot.generation.native_answer import _load_model_pricing, conservative_reservation_usd  # noqa: E402
from wattbot.common import digest  # noqa: E402

MODEL_ID = "deepseek/deepseek-v4.1-flash-1017"
FTS = ROOT / "outputs/research/stage8d_hybrid_evidence/offline_run_20261121_v13/authenticated_kohaku_nodes_fts5.sqlite"
MAN60_DIR = ROOT / "outputs/research/stage18_closure_20261127"
REC_DIR = ROOT / "outputs/research/stage18_rafr_reconciliation_20261127"
OUT_DIR = ROOT / "outputs/research/post_stage18_b5_rafr_20261127"
HARD_CAP_USD = Decimal("0.05")


def _fetch_nodes(db: sqlite3.Connection, node_ids: list[str]) -> list[dict[str, Any]]:
    out = []
    for nid in node_ids:
        row = db.execute("SELECT node_id, document_id, page, kind, text FROM node_fts WHERE node_id=?", (nid,)).fetchone()
        if not row:
            raise KeyError(f"Missing verified FTS node_id: {nid}")
        out.append({"node_id": row[0], "document_id": row[1], "page": row[2], "kind": row[3], "text": row[4]})
    return out


def _format_verified_block(nodes: list[dict[str, Any]], operand_note: str | None = None) -> str:
    parts = []
    for n in nodes:
        parts.append(f"[ref_id={n['document_id']}]\n(Source node: {n['node_id']}, page {n['page']})\n{n['text']}\n[/ref_id={n['document_id']}]")
    if operand_note:
        parts.append(f"[SOURCE-GROUNDED OPERAND STRUCTURE]\n{operand_note}\n[/SOURCE-GROUNDED OPERAND STRUCTURE]")
    return "\n\n".join(parts)


def _inject_o1(base_req: dict[str, Any], verified_block: str) -> dict[str, Any]:
    req = copy.deepcopy(base_req)
    msg = req["messages"][1]["content"]
    marker = "\n\nQuestion:"
    if marker in msg:
        idx = msg.rfind(marker)
        req["messages"][1]["content"] = msg[:idx] + "\n\n" + verified_block + msg[idx:]
    else:
        req["messages"][1]["content"] = msg + "\n\n" + verified_block
    return req


def _build_o2_o3(base_req: dict[str, Any], verified_block: str) -> dict[str, Any]:
    req = copy.deepcopy(base_req)
    msg = req["messages"][1]["content"]
    m_start = msg.find("[ref_id=")
    m_end = msg.rfind("\n\nQuestion:")
    if m_start >= 0 and m_end > m_start:
        req["messages"][1]["content"] = msg[:m_start] + verified_block + msg[m_end:]
    else:
        req["messages"][1]["content"] = verified_block + "\n\n" + msg
    return req


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(f"file:{FTS.as_posix()}?mode=ro", uri=True)
    train = {r["id"]: r for r in csv.DictReader((ROOT / "data/raw/train_QA.csv").open(encoding="utf-8-sig"))}
    pricing = _load_model_pricing(MODEL_ID)

    b5_req_by_q: dict[str, dict[str, Any]] = {}
    with gzip.open(MAN60_DIR / "built_requests_60q_A_vs_B5.jsonl.gz", "rt", encoding="utf-8") as gz:
        for l in gz:
            r = json.loads(l)
            if r["arm"] == "B5":
                b5_req_by_q[r["question_id"]] = r
    with gzip.open(REC_DIR / "built_prod_rafr_triggered.jsonl.gz", "rt", encoding="utf-8") as gz:
        for l in gz:
            r = json.loads(l)
            if r["arm"] == "B5":
                b5_req_by_q[r["question_id"]] = r

    amz_row = db.execute("SELECT node_id FROM node_fts WHERE document_id='amazon2023' AND text LIKE '%0.18%' ORDER BY length(text) DESC LIMIT 1").fetchone()
    amz_nid = amz_row[0] if amz_row else "amazon2023:sec1:p1"

    # Revised diagnostic specifications:
    # - Every question receiving O1/O2/O3 ALSO receives O0_fresh (fresh dispatch of actual B5+RAFR request)
    #   to control generation variance alongside historical O0_hist.
    # - O2 and O3 share strictly identical verified_node_ids; O3 appends only a neutral operand-structure note
    #   (zero gold answer values, zero question-specific answer rules).
    # - q410 (visual comparative limitation) and q052 (precision ambiguity) are documented separately (0 paid calls).
    oracle_specs: list[dict[str, Any]] = [
        # --- 8 TEXT-VERIFIABLE ANSWER FAILURES ---
        {
            "question_id": "q009", "role": "answer_failure",
            "earliest_mechanism": "retrieval_packing_missing_operand_plus_scope_binding",
            "sufficient_source_evidence_established": True,
            "verified_node_ids": ["patterson2021:sec7:p13", "jegham2025:sec10:p14"],
            "conditions": ["O0_fresh", "O1", "O2", "O3"],
            "o3_operand_structure": "Operand A (numerator): GPT-3 training electricity consumption in MWh (patterson2021). Operand B (denominator): annual electricity consumption per average U.S. residential household derived from the household total and household count (jegham2025). Relation: Operand A / Operand B in household-years.",
        },
        {
            "question_id": "q029", "role": "answer_failure",
            "earliest_mechanism": "operand_scope_binding_failure",
            "sufficient_source_evidence_established": True,
            "verified_node_ids": ["li2025b:sec10:p21", amz_nid],
            "conditions": ["O0_fresh", "O2", "O3"],
            "o3_operand_structure": "Operand A (numerator): U.S. average off-site electricity water consumption intensity factor in L/kWh (consumption, not withdrawal; li2025b). Operand B (denominator): AWS on-site data center WUE in L/kWh (amazon2023). Relation: Operand A / Operand B (unitless multiplier).",
        },
        {
            "question_id": "q156", "role": "answer_failure",
            "earliest_mechanism": "planner_no_decomposition_to_retrieval_failure",
            "sufficient_source_evidence_established": True,
            "verified_node_ids": ["strubell2019:sec2:p5", "patterson2021:sec18:p39"],
            "conditions": ["O0_fresh", "O1", "O2", "O3"],
            "o3_operand_structure": "Operand A (numerator): global-average data center overhead multiplier (PUE) used in the earlier language-model training emissions estimate (strubell2019). Operand B (denominator): actual measured PUE for the GPT-3 training facility (patterson2021). Relation: Operand A / Operand B (unitless multiplier).",
        },
        {
            "question_id": "q176", "role": "answer_failure",
            "earliest_mechanism": "retrieval_packing_wrong_section",
            "sufficient_source_evidence_established": True,
            "verified_node_ids": ["ebert2024:sec6:p6"],
            "conditions": ["O0_fresh", "O1", "O2"],
            "o3_operand_structure": None,
        },
        {
            "question_id": "q189", "role": "answer_failure",
            "earliest_mechanism": "retrieval_packing_missing_table_header_to_false_abstention",
            "sufficient_source_evidence_established": True,
            "verified_node_ids": ["patterson2021:sec3:p8", "patterson2021:sec4:p10"],
            "conditions": ["O0_fresh", "O1", "O2"],
            "o3_operand_structure": None,
        },
        {
            "question_id": "q221", "role": "answer_failure",
            "earliest_mechanism": "retrieval_packing_missing_second_doc_table_to_false_abstention",
            "sufficient_source_evidence_established": True,
            "verified_node_ids": ["luccioni2025c:sec11:p12", "gao2025:sec21:p44"],
            "conditions": ["O0_fresh", "O1", "O2", "O3"],
            "o3_operand_structure": "Operand A: BLOOM pre-training energy consumption in MWh (luccioni2025c). Operand B: BigScience BLOOM pre-training energy consumption in MWh (gao2025). Relation: absolute difference |Operand A - Operand B| in MWh.",
        },
        {
            "question_id": "q252", "role": "answer_failure",
            "earliest_mechanism": "over_strict_temporal_qualifier_false_abstention",
            "sufficient_source_evidence_established": True,
            "verified_node_ids": ["gao2025:sec24:p52"],
            "conditions": ["O0_fresh", "O2"],
            "o3_operand_structure": None,
        },
        {
            "question_id": "q451", "role": "answer_failure",
            "earliest_mechanism": "planner_no_decomposition_to_retrieval_failure",
            "sufficient_source_evidence_established": True,
            "verified_node_ids": ["tokenpowerbench2025:sec1:p1"],
            "conditions": ["O0_fresh", "O1", "O2"],
            "o3_operand_structure": None,
        },
        # --- 1 MATCHED SUCCESSFUL CONTROL RECEIVING O1 (citation recovery) ---
        {
            "question_id": "q057", "role": "successful_control_citation_recovery",
            "earliest_mechanism": "correct_answer_missing_gold_doc_citation",
            "sufficient_source_evidence_established": True,
            "verified_node_ids": ["tokenpowerbench2025:sec1:p1"],
            "conditions": ["O0_fresh", "O1"],
            "o3_operand_structure": None,
        },
        # --- 2 SEPARATELY TREATED NON-TEXT-ORACLE FAILURES (0 paid calls) ---
        {
            "question_id": "q052", "role": "treated_separately_precision_ambiguity",
            "earliest_mechanism": "precision_rounding_ambiguity",
            "sufficient_source_evidence_established": True,
            "evidence_gap_note": "Treated separately: luccioni2024 Table 2 reports exact 2.907 kWh while prose rounds to 2.9 kWh (0.24% delta exceeds Score.py 0.1% tolerance; citation F1=1.0). Excluded from paid oracle dispatch.",
            "verified_node_ids": ["luccioni2024:sec6:p7"],
            "conditions": [],
            "o3_operand_structure": None,
        },
        {
            "question_id": "q410", "role": "treated_separately_visual_limitation",
            "earliest_mechanism": "visual_comparative_extraction_failure_to_false_abstention",
            "sufficient_source_evidence_established": False,
            "evidence_gap_note": "Treated separately: no text span in wpf2026 names the peak year; answer resides in Raster Figure p2.1 stacked bar chart where A1-E0 extracted only 2007 without cross-year extrema comparison. Excluded from text oracle dispatch.",
            "verified_node_ids": [],
            "conditions": [],
            "o3_operand_structure": None,
        },
        # --- 3 REFERENCE SUCCESSFUL CONTROLS (O0_hist only, 0 paid calls) ---
        {
            "question_id": "q264", "role": "reference_control_rafr",
            "earliest_mechanism": "none_correct_rafr_recovery",
            "sufficient_source_evidence_established": True,
            "verified_node_ids": [],
            "conditions": [],
            "o3_operand_structure": None,
        },
        {
            "question_id": "q293", "role": "reference_control_b5_win",
            "earliest_mechanism": "none_correct_b5_protected_expansion_win",
            "sufficient_source_evidence_established": True,
            "verified_node_ids": [],
            "conditions": [],
            "o3_operand_structure": None,
        },
        {
            "question_id": "q219", "role": "reference_control_vl_reranker",
            "earliest_mechanism": "none_correct_vl_reranker_control",
            "sufficient_source_evidence_established": True,
            "verified_node_ids": [],
            "conditions": [],
            "o3_operand_structure": None,
        },
    ]

    built_records: list[dict[str, Any]] = []
    dispatch_requests: list[dict[str, Any]] = []
    manifest_items: list[dict[str, Any]] = []

    for sp in oracle_specs:
        qid = sp["question_id"]
        base_rec = b5_req_by_q[qid]
        base_req = base_rec["final_request"]
        nodes = _fetch_nodes(db, sp["verified_node_ids"]) if sp["verified_node_ids"] else []
        cond_entries = []

        # Verify O2 and O3 use identical source nodes
        if "O2" in sp["conditions"] and "O3" in sp["conditions"]:
            assert len(nodes) > 0 and sp["o3_operand_structure"], f"O2/O3 integrity failed for {qid}"

        for cond in sp["conditions"]:
            if cond == "O0_fresh":
                req_obj = copy.deepcopy(base_req)
            elif cond == "O1":
                req_obj = _inject_o1(base_req, _format_verified_block(nodes))
            elif cond == "O2":
                req_obj = _build_o2_o3(base_req, _format_verified_block(nodes))
            elif cond == "O3":
                req_obj = _build_o2_o3(base_req, _format_verified_block(nodes, sp["o3_operand_structure"]))
            else:
                raise ValueError(cond)

            sha = digest(req_obj)
            wire_b = len(json.dumps(req_obj, ensure_ascii=False).encode("utf-8"))
            res_usd = conservative_reservation_usd(wire_b, 8192, pricing)
            est_act = (Decimal(int(wire_b / 3.8)) * pricing["prompt_per_token"]
                       + Decimal(450) * pricing["completion_per_token"]).quantize(Decimal("0.000001"))

            cond_entries.append({
                "condition": cond,
                "request_sha256": sha,
                "wire_bytes": wire_b,
                "conservative_reservation_usd": str(res_usd),
                "est_actual_no_cache_usd": str(est_act),
            })
            dispatch_requests.append({
                "question_id": qid, "role": sp["role"], "condition": cond,
                "request_sha256": sha, "wire_bytes": wire_b,
                "conservative_reservation_usd": str(res_usd),
                "est_actual_no_cache_usd": str(est_act),
            })
            built_records.append({
                "question_id": qid, "role": sp["role"], "condition": cond,
                "request_sha256": sha, "wire_bytes": wire_b, "final_request": req_obj,
            })

        manifest_items.append({
            "question_id": qid,
            "role": sp["role"],
            "question": train[qid]["question"],
            "answer_unit": train[qid]["answer_unit"],
            "earliest_mechanism": sp["earliest_mechanism"],
            "sufficient_source_evidence_established": sp["sufficient_source_evidence_established"],
            "evidence_gap_note": sp.get("evidence_gap_note"),
            "o2_o3_source_evidence_identical": ("O2" in sp["conditions"] and "O3" in sp["conditions"]),
            "verified_source_nodes": [
                {"node_id": n["node_id"], "document_id": n["document_id"], "page": n["page"], "kind": n["kind"], "chars": len(n["text"])}
                for n in nodes
            ],
            "conditions": cond_entries,
        })

    with gzip.open(OUT_DIR / "built_oracle_diagnostic_requests.jsonl.gz", "wt", encoding="utf-8") as gz:
        for r in built_records:
            gz.write(json.dumps(r, ensure_ascii=False) + "\n")

    tot_est = sum((Decimal(r["est_actual_no_cache_usd"]) for r in dispatch_requests), Decimal(0))
    tot_est_cached = (tot_est * Decimal("0.75")).quantize(Decimal("0.000001"))
    max_res = max((Decimal(r["conservative_reservation_usd"]) for r in dispatch_requests), default=Decimal(0))
    seq_peak_no_cache = (tot_est + max_res).quantize(Decimal("0.000001"))
    seq_peak_cached = (tot_est_cached + max_res).quantize(Decimal("0.000001"))
    tot_sim_res = sum((Decimal(r["conservative_reservation_usd"]) for r in dispatch_requests), Decimal(0))
    fits_cap = seq_peak_no_cache <= HARD_CAP_USD

    manifest = {
        "schema": "wattbot-post-stage18-oracle-evidence-manifest-v2-revised",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "status": "READY_FITS_CAP" if fits_cap else "STOP_EXCEEDS_CAP",
        "diagnostic_only_warning": "Oracle conditions O1/O2/O3 are strictly diagnostic upper-bound probes, not deployable retrieval configurations. O0_fresh controls generation variance. Zero gold answer strings used as instructions.",
        "model_config": {
            "model_id": MODEL_ID, "provider": "Wafer", "reasoning_enabled": True,
            "reasoning_effort": "medium", "temperature": 0.0, "max_tokens": 8192,
            "serializer": "parse_native_answer(deterministic_v2=True) + D1",
        },
        "zero_touch_15_untouched": True,
        "items": manifest_items,
    }
    (OUT_DIR / "B5_RAFR_ORACLE_EVIDENCE_MANIFEST.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    budget = {
        "schema": "wattbot-post-stage18-diagnostic-budget-v2-revised",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "status": "READY_FITS_CAP" if fits_cap else "STOP_EXCEEDS_CAP",
        "authorized_sequential_hard_cap_usd": str(HARD_CAP_USD),
        "fits_sequential_hard_cap_no_cache": fits_cap,
        "total_fresh_m1_requests": len(dispatch_requests),
        "condition_breakdown": {
            c: sum(1 for r in dispatch_requests if r["condition"] == c)
            for c in ("O0_fresh", "O1", "O2", "O3")
        },
        "treated_separately_zero_calls": ["q052 (precision ambiguity)", "q410 (visual comparative limitation)"],
        "estimated_actual_spend_no_cache_usd": str(tot_est),
        "estimated_actual_spend_with_wafer_cache_usd": str(tot_est_cached),
        "max_single_request_reservation_usd": str(max_res),
        "sequential_peak_committed_no_cache_usd": str(seq_peak_no_cache),
        "sequential_peak_committed_with_cache_usd": str(seq_peak_cached),
        "sum_of_simultaneous_8192tok_reservations_usd": str(tot_sim_res),
        "requests": dispatch_requests,
    }
    (OUT_DIR / "B5_RAFR_DIAGNOSTIC_BUDGET.json").write_text(json.dumps(budget, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in budget.items() if k != "requests"}, indent=2))
    db.close()


if __name__ == "__main__":
    main()
