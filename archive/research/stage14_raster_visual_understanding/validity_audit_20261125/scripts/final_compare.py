"""Corrected-runtime composites scored under D0/D1/A1/D2 (audit only; nothing written to the Stage 14 run).

Composites:
  R2c = Stage 14 ChartVerse records, with ONLY runtime-invalid requests (OOM / all-NaN) replaced by the audit's
        BF16-LM/FP16-vision rebalanced reruns (E2b, E3). Every other record is the original FP16 output.
  R3c = PP-Chart2Table FP32 rerun of all 18 extraction requests (same checkpoint, image, preprocessing, decoding).
"""
from __future__ import annotations

from collections import Counter
import json

import rescore as R
from repro.stage13.raster_eval import SPEC
from repro.stage14 import evaluate as E

EXP = R.AUDIT / "experiments"
POS = [f for f in SPEC if f != "q511"]
NEG = ["N01", "N02", "N03", "N04", "N05", "N06", "N07"]


def jl(name):
    path = EXP / name
    return [json.loads(l) for l in path.read_text().splitlines() if l] if path.exists() else []


def r2_composite():
    base = R.latest("R2")
    swaps = {}
    for rec in jl("E2b_chartverse_mixed_rebalanced.jsonl") + jl("E3_chartverse_p05_recovery.jsonl"):
        if rec["status"] == "ok":
            swaps[(rec["figure_id"], rec["task"])] = {**rec, "status": "ok"}
    out, replaced = {}, []
    for key, rec in base.items():
        invalid = rec["status"] != "ok" or set(rec.get("output_token_ids") or [None]) == {0}
        if invalid and key in swaps:
            out[key] = swaps[key]
            replaced.append(key)
        else:
            out[key] = rec
    return out, replaced


def r3_composite():
    rows = jl("paddle_fp32_gpu_all18.jsonl")
    return {(r["figure_id"], "table"): {"status": "ok", "structured_result": {"res": {"result": r["result"]}},
                                        "figure_id": r["figure_id"]} for r in rows}


def score(arm_label, recs, kind, variant):
    v = R.VARIANTS[variant]
    policy = E.read(E.DEFAULT_RUN / ("R2_EVALUATION_PROTOCOL.json" if kind == "R2" else "EVALUATION_PROTOCOL.json"))
    eos = {"R1": {248044}, "R2": {151645, 151643}}.get(kind, set())
    task = "table" if kind in ("R0", "R3") else "evidence"
    per_point, c = [], Counter()
    for fid in POS:
        rec = recs.get((fid, task))
        n = sum(len(r) for _, r in SPEC[fid]["series"].values())
        if rec is None or rec.get("status", "ok") != "ok":
            per_point += [{"figure_id": fid, "outcome": "not_executed"}] * n
            c["not_executed"] += n
            continue
        series, _, _ = R.series_for(kind, fid, rec, policy, eos, v["json_fix"], v["ticks"], v.get("pre_think", False))
        for p in R.numeric(fid, series, task == "table", v["positional_all"], v["interp"]):
            per_point.append({"figure_id": fid, **p})
            c[p["outcome"]] += 1
    neg = {}
    for fid in NEG:
        rec = recs.get((fid, task))
        if rec is None or rec.get("status", "ok") != "ok":
            neg[fid] = "not_executed"
            continue
        series, result, _ = R.series_for(kind, fid, rec, policy, eos, v["json_fix"], v["ticks"], v.get("pre_think", False))
        neg[fid] = sum(len(E.points(s)) for s in series)
    executed = 74 - c["not_executed"]
    return per_point, {"correct": c["correct"], "wrong_y": c["wrong_y"], "missing": c["missing"],
                       "not_executed": c["not_executed"], "executed_points": executed,
                       "conditional": f"{c['correct']}/{executed}", "full": f"{c['correct']}/74",
                       "nonchart_numeric_claims": {k: v for k, v in neg.items()},
                       "nonchart_emitting": sum(isinstance(x, int) and x > 0 for x in neg.values())}


def main():
    r2c, replaced = r2_composite()
    arms = {"R0_deplot": ("R0", R.latest("R0")), "R1_qwen": ("R1", R.latest("R1")),
            "R2_chartverse_as_run": ("R2", R.latest("R2")), "R2c_chartverse_corrected_runtime": ("R2", r2c),
            "R3_paddle_as_run_fp16": ("R3", R.latest("R3")), "R3c_paddle_fp32": ("R3", r3_composite())}
    variants = ["D0_strict", "D1_all_format", "D1_all_format_plus_prethink", "D1_D2_plus_prethink"]
    results, points = {}, {}
    for label, (kind, recs) in arms.items():
        for variant in variants:
            pp, s = score(label, recs, kind, variant)
            results.setdefault(label, {})[variant] = s
            points.setdefault(label, {})[variant] = pp
    paired = {}
    for variant in variants:
        for a, b in (("R1_qwen", "R2c_chartverse_corrected_runtime"), ("R1_qwen", "R3c_paddle_fp32"),
                     ("R2c_chartverse_corrected_runtime", "R3c_paddle_fp32"), ("R1_qwen", "R0_deplot")):
            c, both_exec = Counter(), Counter()
            for pa, pb in zip(points[a][variant], points[b][variant], strict=True):
                ca, cb = pa["outcome"] == "correct", pb["outcome"] == "correct"
                c["both" if ca and cb else "only_" + a if ca else "only_" + b if cb else "neither"] += 1
                if "not_executed" not in (pa["outcome"], pb["outcome"]):
                    both_exec["n"] += 1
                    both_exec[a] += ca
                    both_exec[b] += cb
            paired.setdefault(variant, {})[f"{a}__vs__{b}"] = {"overlap": dict(c), "on_jointly_executed": dict(both_exec)}
    out = {"r2_replaced_requests": replaced, "results": results, "paired": paired}
    (EXP / "FINAL_COMPARISON.json").write_text(json.dumps(out, indent=1))
    (EXP / "FINAL_COMPARISON_PER_POINT.json").write_text(json.dumps(points, indent=1, ensure_ascii=False))
    print("replaced:", replaced)
    for label, vs in results.items():
        print(f"{label:34s}", " | ".join(f"{k.replace('_all_format','').replace('_plus_prethink','+A1')}: {s['full']} (exec {s['executed_points']}, wrong {s['wrong_y']}, neg {s['nonchart_emitting']})" for k, s in vs.items()))
    for variant in ("D0_strict", "D1_all_format_plus_prethink"):
        for k, v in paired[variant].items():
            print(variant, k, v)


if __name__ == "__main__":
    main()
