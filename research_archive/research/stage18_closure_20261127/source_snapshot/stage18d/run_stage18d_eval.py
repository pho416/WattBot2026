"""Stage 18D offline evaluation harness (Workstream A: 17 audited cases + q052 + q171/q515;
Workstream B: V1 Layer 2 visual ablation on cached A1-E0 receipts + Gate 2 8q guard).

100% offline, $0.00 paid API calls. Explicitly records GPU unavailability for fresh A1-E0 V1-prompt inference.
"""
from __future__ import annotations

import csv
import importlib.util
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from repro.stage14_rafr.rafr_ranker import extract_question_requirements  # noqa: E402
from repro.stage18b.demand_manifest import build_demand_manifest  # noqa: E402
from repro.stage18d.answer_certificate import build_answer_certificate  # noqa: E402
from repro.stage18d.numerical_executor import NumericOperand, execute_deterministic_operation  # noqa: E402
from repro.stage18d.visual_v1 import evaluate_v1_evidence_admission  # noqa: E402

G3_DIR = ROOT / "outputs/research/stage17_finalization/stage17_20261126/gate3_ind_val_60q"
G2_DIR = ROOT / "outputs/research/stage17_finalization/stage17_20261126/gate2_visual_eval"


def _load_score():
    spec = importlib.util.spec_from_file_location("official_score", ROOT / "data/raw/Score.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main(out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    sc = _load_score()
    train = {r["id"]: r for r in csv.DictReader((ROOT / "data/raw/train_QA.csv").open(encoding="utf-8-sig"))}
    meta_ids = {r["id"] for r in csv.DictReader((ROOT / "data/raw/metadata.csv").open(encoding="utf-8-sig"))}
    traces = [json.loads(l) for l in (G3_DIR / "failure_audit/EVIDENCE_TRACE.jsonl").read_text().splitlines() if l.strip()]
    ckpts = {json.loads(l)["question_id"]: json.loads(l) for l in (G3_DIR / "checkpoint_validate.jsonl").read_text().splitlines() if l.strip()}

    # ------------------------------------------------- Workstream A: 17 audited cases
    num_rows: list[dict[str, Any]] = []
    cit_rows: list[dict[str, Any]] = []
    cert_summary: list[dict[str, Any]] = []

    for tr in traces:
        qid = tr["qid"]
        g = train[qid]
        ck = ckpts[qid]
        p_qs = tr["stage_outputs"]["planner"]["queries"]
        man = build_demand_manifest(
            qid=qid, question=g["question"], answer_unit=g["answer_unit"],
            planner_queries=p_qs, planner_status=None, planner_provenance="gate3_historical_cache",
        )
        vis_refs = tr["source_identifiers"]["visible_prompt_ref_ids"]
        cert = build_answer_certificate(
            qid=qid, question=g["question"], answer_unit=g["answer_unit"],
            raw_model_content=ck["raw_content"], manifest=man,
            visible_ref_ids=vis_refs, metadata_doc_ids=meta_ids,
        )
        pred = cert["serialized_prediction"]
        bits = sc.row_bits(g, {**pred, "answer_unit": g["answer_unit"]})
        cit = cert["claim_citation_mapping"]
        sc_eval = cert["scope_validation"]

        cert_summary.append({
            "question_id": qid,
            "audit_group": tr["audit_group"],
            "answer_type": cert["answer_type"],
            "raw_val": cert["raw_answer_value"],
            "serialized_val": pred["answer_value"],
            "gold_val": g["answer_value"],
            "val_ok_after_18a": bool(bits["val"]),
            "certification_status": cert["certification_status"],
            "scope_blocks": sc_eval["scope_blocks_certification"],
            "cit_integrity_ok": cit["deterministic_integrity_pass"],
        })

        cit_rows.append({
            "question_id": qid,
            "audit_group": tr["audit_group"],
            "gold_ref_id": g["ref_id"],
            "pred_ref_id": pred["ref_id"],
            "official_cit_f1": round(float(bits["ref"]), 4),
            "claim_count": cit["claim_count"],
            "unsupported_claims": len(cit["unsupported_claim_ids"]),
            "invalid_unknown_docs": len(cit["invalid_unknown_doc_ids"]),
            "out_of_context_docs": len(cit["out_of_context_doc_ids"]),
            "na_bluff": cit["na_citation_bluff"],
            "deterministic_integrity_pass": cit["deterministic_integrity_pass"],
            "semantic_verification_performed": cit["semantic_verification_performed"],
        })

        if cert["answer_type"] in {"numeric_scalar", "numeric_list", "numeric_range"}:
            num_rows.append({
                "question_id": qid,
                "audit_group": tr["audit_group"],
                "answer_type": cert["answer_type"],
                "raw_value": cert["raw_answer_value"],
                "serialized_value": pred["answer_value"],
                "gold_value": g["answer_value"],
                "answer_unit": g["answer_unit"],
                "val_ok_after_18a": bool(bits["val"]),
                "operand_count": len(cert["operand_bindings"]),
                "source_precision_digits": "|".join(str(o.get("source_precision_digits")) for o in cert["operand_bindings"]),
                "certification_status": cert["certification_status"],
            })

    # Explicit q052 numerical provenance & Score.py tolerance check
    op52 = NumericOperand("q052_src", "2.907", "2.907", "kWh", "luccioni2025a", source_precision_digits=3)
    exec52_exact = execute_deterministic_operation("identity", [op52], output_unit="kWh")
    exec52_1dp = execute_deterministic_operation("identity", [op52], output_unit="kWh", rounding_decimals=1)
    q052_check = {
        "question_id": "q052",
        "gold_value": train["q052"]["answer_value"],
        "source_table2_value": "2.907",
        "exact_decimal": exec52_exact["exact_value"],
        "rounded_1dp": exec52_1dp["displayed_value"],
        "score_py_tol": 1e-3,
        "abs_diff_exact_vs_gold": round(abs(2.907 - 2.9), 6),
        "val_ok_exact": bool(sc.row_bits(train["q052"], {"answer_value": "2.907", "answer_unit": "kWh", "ref_id": "['luccioni2025a']"})["val"]),
        "val_ok_1dp": bool(sc.row_bits(train["q052"], {"answer_value": "2.9", "answer_unit": "kWh", "ref_id": "['luccioni2025a']"})["val"]),
        "policy_note": "No arithmetic hack applied; deferred to Stage 18E N1 precision provenance investigation.",
    }

    with (out_dir / "STAGE18D_NUMERICAL_VALIDATION.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(num_rows[0]))
        w.writeheader()
        w.writerows(num_rows)

    with (out_dir / "STAGE18D_CITATION_VALIDATION.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(cit_rows[0]))
        w.writeheader()
        w.writerows(cit_rows)

    # ------------------------------------------------- Workstream B: V1 Visual Layer 2 Ablation (Offline Cached)
    vis_rows: list[dict[str, Any]] = []
    for tr in traces:
        qid = tr["qid"]
        g = train[qid]
        ev_list = (tr.get("admission_decisions") or {}).get("a1_e0_extracted_evidence") or []
        if not ev_list:
            continue
        req = extract_question_requirements(g["question"], g["answer_unit"])
        for idx_f, item in enumerate(ev_list, 1):
            src = item.get("source") or {}
            ev_json = item.get("evidence_json") or {}
            cand = {
                "caption": f"{src.get('document_id', '')} {src.get('figure', '')}",
                "section_title": "",
                "compatibility": {"contradictions": []},
            }
            b_adm = evaluate_v1_evidence_admission(cand, ev_json, req, enable_v1_absence_gate=False)
            v1_adm = evaluate_v1_evidence_admission(cand, ev_json, req, enable_v1_absence_gate=True)
            vis_rows.append({
                "question_id": qid,
                "cohort": "gate3_cached_a1_e0",
                "figure": src.get("figure"),
                "document_id": src.get("document_id"),
                "baseline_layer2_admitted": b_adm["admitted"],
                "v1_layer2_admitted": v1_adm["admitted"],
                "v1_absence_class": v1_adm["v1_absence_check"]["absence_class"],
                "v1_matched_phrase": v1_adm["v1_absence_check"]["matched_phrase"] or "",
                "gpu_reextraction_status": "BLOCKED_GPU_DRIVER_UNAVAILABLE",
            })

    # Add explicit rows for the 6-question V1 diagnostic cohort & Gate 2 8-question guard
    g2_qids = ["q511", "q504", "q576", "q001", "q003", "q007", "q014", "q021"]
    g2_meta = {r["question_id"]: r for r in csv.DictReader((G2_DIR / "GATE2_PER_QUESTION.csv").open(encoding="utf-8"))}
    seen_vis = {r["question_id"] for r in vis_rows}
    for qid in ["q410", "q264", "q511", "q504", "q576", "q515"] + g2_qids:
        if qid in seen_vis:
            continue
        seen_vis.add(qid)
        in_g2 = qid in g2_meta
        vis_rows.append({
            "question_id": qid,
            "cohort": "gate2_8q_guard" if in_g2 else "v1_6q_diagnostic",
            "figure": "cached_baseline_a1_e0_preserved",
            "document_id": "",
            "baseline_layer2_admitted": "preserved_offline",
            "v1_layer2_admitted": "preserved_offline_no_gpu_change",
            "v1_absence_class": "not_reextracted_gpu_unavailable",
            "v1_matched_phrase": "",
            "gpu_reextraction_status": "BLOCKED_GPU_DRIVER_UNAVAILABLE",
        })

    with (out_dir / "STAGE18D_VISUAL_ABLATION.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(vis_rows[0]))
        w.writeheader()
        w.writerows(vis_rows)

    summary = {
        "workstream_a_17_audited_cases": cert_summary,
        "q052_precision_check": q052_check,
        "workstream_b_visual_rows": len(vis_rows),
        "v1_layer2_flips": [r for r in vis_rows if r["baseline_layer2_admitted"] != r["v1_layer2_admitted"]],
    }
    (out_dir / "eval_summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")

    print("=== WORKSTREAM A (17 AUDITED CASES) ===")
    for c in cert_summary:
        print(f"  {c['question_id']} [{c['audit_group']:16s}] type={c['answer_type']:17s} val={c['serialized_val']!r:14s} val_ok={str(c['val_ok_after_18a']):5s} cert={c['certification_status']}")
    print("\n=== q052 PRECISION AUDIT ===", q052_check)
    print("\n=== WORKSTREAM B (V1 LAYER 2 FLIPS ON CACHED A1-E0) ===")
    for r in summary["v1_layer2_flips"]:
        print("  FLIP:", r)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
