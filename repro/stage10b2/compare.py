"""Stage 10B.2: rerun the Stage 10B.1 chart set with the repaired extractor and
compare against the immutable Stage 10B.1 results. Writes only to
outputs/research/stage10b2_geometry_repairs/. No provider calls, no labels.
"""
from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "repro/stage10b1"))
import fitz  # noqa: E402
import run_extraction as rx  # noqa: E402  (Stage 10B.1 runner, reused unchanged)
import evaluate as ev  # noqa: E402  (Stage 10B.1 oracle helpers, post-extraction only)
import integrate_q565 as integ  # noqa: E402
from wattbot import figure_vector_extractor as fx  # noqa: E402

OLD = ROOT / "outputs/research/stage10b1_vector_generalization"
OUT = ROOT / "outputs/research/stage10b2_geometry_repairs"


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def panel_summary(ex):
    return [{"status": p["status"], "reason": p.get("reason"), "panel_title": p.get("panel_title"),
             "unit": p.get("unit"), "categories": [c["category"] for c in p.get("categories", [])],
             "values": [(c["category"], col["series"], round(col["total"], 6), round(col["uncertainty"], 6),
                         col["status"]) for c in p.get("categories", []) for col in c["columns"]]}
            for p in ex.get("panels", [])]


def rerun(old_row, hashes):
    doc, page, cid = old_row["document_id"], old_row["physical_page"], old_row["chart_id"]
    if old_row["region_source"] == "caption_region":
        label = cid.split(":")[-1]
        regs = rx.regions_for(doc, page, label)
        if len(regs) != 1:
            return {"chart_id": cid, "extraction": {"status": "INCOMPLETE", "reason": f"caption_region_count={len(regs)}",
                                                    "panels": []}, "region_pt": None}
        return rx.run_one(cid, old_row["group"], doc, page, regs[0][1], "caption_region", hashes)
    region = tuple(old_row["region_pt"]) if old_row.get("region_pt") else None
    return rx.run_one(cid, old_row["group"], doc, page, region, old_row["region_source"], hashes)


def baseline_columns(doc, page_no, region):
    """Diagnostic: distinct bar x-spans standing on the lowest shared baseline inside a region."""
    with fitz.open(ROOT / "data/papers" / f"{doc}.pdf") as d:
        rects = fx._primitives(d[page_no - 1], region)[0]
    rects = [r for r in rects if min(r["fill"]) <= 0.97 and r["x1"] - r["x0"] >= 1.0]
    if not rects:
        return 0
    base = max(r["y1"] for r in rects)
    return len({(round(r["x0"], 1), round(r["x1"], 1)) for r in rects if abs(r["y1"] - base) <= 0.5})


def main() -> int:
    if OUT.exists() and any(OUT.iterdir()):
        raise SystemExit("Stage 10B.2 outputs already exist; never overwrite")
    OUT.mkdir(parents=True, exist_ok=True)
    hashes = rx.manifest_hashes()
    old_rows = [json.loads(l) for l in (OLD / "EXTRACTION_RESULTS.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    results, diff_rows = [], []
    for old in old_rows:
        new = rerun(old, hashes)
        again = rerun(old, hashes)
        new["repeat_identical"] = json.dumps(again["extraction"], sort_keys=True, default=str) == json.dumps(
            new["extraction"], sort_keys=True, default=str)
        before, after = panel_summary(old["extraction"]), panel_summary(new["extraction"])
        results.append({"chart_id": old["chart_id"], "group": old["group"], "document_id": old["document_id"],
                        "source_sha256": new["extraction"].get("source_sha256"), "physical_page": old["physical_page"],
                        "region_before": old.get("region_pt"), "region_after": new.get("region_pt"),
                        "status_before": old["extraction"]["status"], "status_after": new["extraction"]["status"],
                        "reason_before": old["extraction"].get("reason"), "reason_after": new["extraction"].get("reason"),
                        "panels_before": before, "panels_after": after, "values_changed": before != after,
                        "repeat_identical": new["repeat_identical"], "extraction_after": new["extraction"]})
        diff_rows.append([old["chart_id"], old["group"], old["extraction"]["status"], old["extraction"].get("reason"),
                          new["extraction"]["status"], new["extraction"].get("reason"),
                          json.dumps([(p["status"], p["reason"]) for p in before]),
                          json.dumps([(p["status"], p["reason"]) for p in after]),
                          before != after, new["repeat_identical"],
                          json.dumps(old.get("region_pt")), json.dumps(new.get("region_pt"))])

    # Han2026 diagnostics: old half-page region under the repaired code, and bar columns per region.
    han_old = next(r for r in old_rows if r["chart_id"] == "han2026:p49:Figure 6")
    han_new = next(r for r in results if r["chart_id"] == "han2026:p49:Figure 6")
    replay_old_region = fx.extract_bar_charts(ROOT / "data/papers/han2026.pdf", hashes["han2026"], 49,
                                              tuple(han_old["region_pt"]))
    han = {"old_region": han_old["region_pt"], "new_region": han_new["region_after"],
           "baseline_bar_columns_old_region": baseline_columns("han2026", 49, tuple(han_old["region_pt"])),
           "baseline_bar_columns_new_region": baseline_columns("han2026", 49, tuple(han_new["region_after"])),
           "old_region_under_repaired_code": [(p["status"], p.get("reason")) for p in replay_old_region["panels"]]}

    # q565 / Fig. 5 numerical regression (author oracle applied after extraction).
    fig5_new = next(r for r in results if r["chart_id"] == "xia2024:Fig. 5")
    comps = ev.author_comparisons({"chart_id": "xia2024:Fig. 5", "extraction": fig5_new["extraction_after"]},
                                  json.loads((OLD / "ORACLE_REFERENCES.json").read_text(encoding="utf-8")))
    within = [abs(v - ref) <= ev.tolerance(panel["axis"], d) for _, panel, _, _, v, u, ref, d, _ in comps]
    covered = [abs(v - ref) <= u + 0.5 * 10 ** (-d) for _, panel, _, _, v, u, ref, d, _ in comps]
    q565 = next((v, u) for _, p, cat, m, v, u, ref, d, _ in comps
                if p["panel_title"] == "Mixtral" and cat == "Sparse(bsz=1)" and m == "total")
    regression = {"fig5_values_identical_to_stage10b1": not fig5_new["values_changed"],
                  "author_comparisons": len(comps), "within_tolerance": sum(within), "interval_covered": sum(covered),
                  "q565_total": q565[0], "q565_uncertainty": q565[1], "q565_author_value": 1.97018}

    # q565 integration rerun into the Stage 10B.2 directory (same checks as Stage 10B.1).
    integ.OUT = OUT
    integration_exit = integ.main()
    integration = json.loads((OUT / "INTEGRATION_RECEIPT.json").read_text(encoding="utf-8"))
    final_path = OUT / "FINAL_REQUEST_q565_BD_C2_FIGURE.json"
    final_same = (sha(final_path) == sha(OLD / "FINAL_REQUEST_q565_BD_C2_FIGURE.json")) if final_path.exists() else None

    controls = {r["chart_id"]: (r["status_after"], r["reason_after"]) for r in results if r["group"] == "negative_control"}
    gs = next(r for r in results if r["chart_id"] == "greenserv2026:Figure 2")
    with (OUT / "BEFORE_AFTER.csv").open("w", encoding="utf-8", newline="") as handle:
        w = csv.writer(handle)
        w.writerow(["chart_id", "group", "status_before", "reason_before", "status_after", "reason_after",
                    "panels_before", "panels_after", "values_changed", "repeat_identical", "region_before", "region_after"])
        w.writerows(diff_rows)
    with (OUT / "EXTRACTION_RESULTS_AFTER.jsonl").open("w", encoding="utf-8") as handle:
        for r in results:
            handle.write(json.dumps(r, ensure_ascii=False, default=str) + "\n")
    receipt = {"schema": "wattbot-stage10b2-geometry-repairs-v1",
               "stage10b1_decision_preserved": "SOURCE_SPECIFIC_FEASIBILITY_ONLY",
               "extractor_sha256": sha(ROOT / "wattbot/figure_vector_extractor.py"),
               "stage10b1_extraction_sha256": sha(OLD / "EXTRACTION_RESULTS.jsonl"),
               "han2026": han, "q565_regression": regression,
               "integration": {"status": integration["status"], "exit": integration_exit,
                               "checks": integration["checks"],
                               "selection_ranking": integration["selection"]["ranking"],
                               "final_request_identical_to_stage10b1": final_same,
                               "cross_document_controls_rejected": integration["cross_document_controls_rejected"],
                               "candidate_json_unchanged": integration["candidate_json_unchanged"]},
               "negative_controls": controls,
               "greenserv_fig2_panels_after": [(p["status"], p["reason"]) for p in gs["panels_after"]],
               "all_repeat_identical": all(r["repeat_identical"] for r in results),
               "changed_charts": [r["chart_id"] for r in results if r["values_changed"] or
                                  r["status_before"] != r["status_after"]],
               "provider_calls": 0, "labels_read": 0}
    (OUT / "COMPARISON_RECEIPT.json").write_text(json.dumps(receipt, indent=2, ensure_ascii=False, default=str) + "\n",
                                                 encoding="utf-8")
    print(json.dumps({k: receipt[k] for k in ("han2026", "q565_regression", "integration", "negative_controls",
                                              "greenserv_fig2_panels_after", "all_repeat_identical", "changed_charts")},
                     indent=2, ensure_ascii=False, default=str))
    for row in diff_rows:
        print(row[:10])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
