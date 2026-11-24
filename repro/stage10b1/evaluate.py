"""Stage 10B1 post-extraction evaluation (oracle side). Never imported by the extractor.

Inputs: EXTRACTION_RESULTS.jsonl (frozen), ORACLE_REFERENCES.json, PDF words for
the pre-registered printed-data-label oracle, INTEGRATION_RECEIPT.json.
Outputs: POST_EXTRACTION_COMPARISON.csv, EVALUATION_RECEIPT.json (decision).
"""
from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path
import re
import sys

import fitz

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "outputs/research/stage10b1_vector_generalization"
NUM = re.compile(r"^[+-]?\d+(?:\.(\d+))?%?$")


def tolerance(axis, decimals):
    return 0.005 * (axis["tick_max"] - axis["tick_min"]) + 0.5 * 10 ** (-decimals)


def author_comparisons(row, oracle):
    refs = oracle["charts"].get(row["chart_id"])
    out = []
    if not refs:
        return out
    for p_index, panel in enumerate(row["extraction"].get("panels", [])):
        ref_panel = refs.get(panel.get("panel_title") or "")
        if panel.get("status") != "VERIFIED" or not ref_panel:
            continue
        d = ref_panel["decimals"]
        for cat in panel["categories"]:
            comps = ref_panel["components"].get(cat["category"])
            if comps is None:
                continue
            for col in cat["columns"]:
                if col["status"] != "VERIFIED":
                    continue
                out.append((p_index, panel, cat["category"], "total", col["total"], col["uncertainty"],
                            sum(comps.values()), d, "author_table_sum"))
                for seg in col["segments"]:
                    if seg["status"] == "VERIFIED" and seg["legend"] in comps:
                        out.append((p_index, panel, cat["category"], f"component:{seg['legend']}", seg["value"],
                                    seg["uncertainty"], comps[seg["legend"]], d, "author_table"))
    return out


def data_label_comparisons(row, words):
    out, columns = [], 0
    for p_index, panel in enumerate(row["extraction"].get("panels", [])):
        if panel.get("status") != "VERIFIED":
            continue
        for cat in panel["categories"]:
            for col in cat["columns"]:
                if col["status"] != "VERIFIED":
                    continue
                columns += 1
                top = col["y_top_pt"]
                cands = []
                for w in words:
                    m = NUM.match(w[4])
                    cx = (w[0] + w[2]) / 2
                    if m and col["x0_pt"] <= cx <= col["x1_pt"] and top - 8 <= w[3] <= top + 8:
                        cands.append((abs(w[3] - top), w, m))
                if cands:
                    _, w, m = min(cands, key=lambda c: c[0])
                    decimals = len(m.group(1) or "")
                    value = float(w[4].rstrip("%"))
                    out.append((p_index, panel, cat["category"], "total", col["total"], col["uncertainty"],
                                value, decimals, "printed_data_label"))
    return out, columns


def main() -> int:
    target = OUT / "EVALUATION_RECEIPT.json"
    if target.exists():
        raise SystemExit("Evaluation receipt already exists; never overwrite")
    rows = [json.loads(l) for l in (OUT / "EXTRACTION_RESULTS.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    oracle = json.loads((OUT / "ORACLE_REFERENCES.json").read_text(encoding="utf-8"))
    integration = json.loads((OUT / "INTEGRATION_RECEIPT.json").read_text(encoding="utf-8"))
    comparison_rows, charts = [], []
    for row in rows:
        ex = row["extraction"]
        comps = author_comparisons(row, oracle)
        label_comps, n_cols = [], 0
        if ex.get("panels"):
            region = row.get("region_pt")
            with fitz.open(ROOT / "data/papers" / f"{row['document_id']}.pdf") as doc:
                words = doc[row["physical_page"] - 1].get_text("words",
                                                              clip=fitz.Rect(*region) if region else None)
            label_comps, n_cols = data_label_comparisons(row, words)
        label_coverage = (len(label_comps) / n_cols) if n_cols else 0.0
        usable = comps + (label_comps if label_coverage >= 0.5 else [])
        results = []
        for p_index, panel, category, measure, value, u, ref, d, source in usable:
            err = abs(value - ref)
            tol = tolerance(panel["axis"], d)
            results.append({"within_tolerance": err <= tol, "covered": err <= u + 0.5 * 10 ** (-d)})
            comparison_rows.append([row["chart_id"], row["group"], row["document_id"], ex.get("source_sha256"),
                                    row["physical_page"], p_index, panel.get("panel_title"), category, measure,
                                    f"{value:.6g}", f"{u:.3g}", f"{ref:.6g}", d, source, f"{err:.3g}", f"{tol:.3g}",
                                    err <= tol, err <= u + 0.5 * 10 ** (-d)])
        verified_panels = sum(p.get("status") == "VERIFIED" for p in ex.get("panels", []))
        compared = len(results)
        coverage = sum(r["covered"] for r in results) / compared if compared else None
        charts.append({
            "chart_id": row["chart_id"], "group": row["group"], "status": ex["status"], "reason": ex.get("reason"),
            "verified_panels": verified_panels, "panels": len(ex.get("panels", [])),
            "repeat_identical": row.get("repeat_identical"), "compared_values": compared,
            "within_tolerance": sum(r["within_tolerance"] for r in results), "interval_coverage": coverage,
            "data_label_coverage": round(label_coverage, 3) if n_cols else None,
            "oracle": ("author_table" if comps else "printed_data_label" if label_coverage >= 0.5
                       else ("NO_INDEPENDENT_ORACLE" if verified_panels else None)),
            "numerically_correct": bool(compared) and all(r["within_tolerance"] for r in results)
            and coverage >= 0.9})
    with (OUT / "POST_EXTRACTION_COMPARISON.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["chart_id", "group", "document_id", "source_sha256", "physical_page", "panel_index",
                         "panel_title", "category", "measure", "extracted_value", "uncertainty", "reference_value",
                         "reference_decimals", "reference_source", "abs_error", "tolerance", "within_tolerance",
                         "interval_covers_reference"])
        writer.writerows(comparison_rows)

    by_group = lambda g: [c for c in charts if c["group"] == g]
    seen_ok = all(c["verified_panels"] and c["numerically_correct"] for c in by_group("seen_regression"))
    independent = [c for c in by_group("named_held_out") + by_group("unseen_corpus")
                   if c["verified_panels"] and c["numerically_correct"]]
    false_verified = [r for r in comparison_rows if not r[16]]
    controls = by_group("negative_control")
    gs = next(c for c in charts if c["chart_id"] == "greenserv2026:Figure 2")
    negative_ok = (all(c["status"] == "INCOMPLETE" for c in controls)
                   and gs["verified_panels"] == 0
                   and integration.get("cross_document_controls_rejected") is True)
    integration_ok = integration.get("status") == "PASS"
    if seen_ok and independent and not false_verified and negative_ok and integration_ok:
        decision = "GENERALIZABLE_VECTOR_RECOVERY_PASS"
    elif seen_ok and not independent and not false_verified and negative_ok and integration_ok:
        decision = "SOURCE_SPECIFIC_FEASIBILITY_ONLY"
    else:
        decision = "FIGURE_RECOVERY_INCOMPLETE"
    receipt = {"schema": "wattbot-stage10b1-evaluation-v1", "decision": decision,
               "preregistration_sha256": hashlib.sha256((OUT / "PREREGISTRATION.json").read_bytes()).hexdigest(),
               "extraction_results_sha256": hashlib.sha256((OUT / "EXTRACTION_RESULTS.jsonl").read_bytes()).hexdigest(),
               "oracle_sha256": hashlib.sha256((OUT / "ORACLE_REFERENCES.json").read_bytes()).hexdigest(),
               "criteria": {"seen_regression_ok": seen_ok,
                            "independent_verified_and_correct": [c["chart_id"] for c in independent],
                            "false_verified_values": len(false_verified), "negative_controls_ok": negative_ok,
                            "integration_ok": integration_ok},
               "charts": charts, "provider_calls": 0, "labels_read_by_pipeline": 0}
    target.write_text(json.dumps(receipt, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({"decision": decision, "criteria": receipt["criteria"]}, indent=2))
    for c in charts:
        print(json.dumps(c, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
