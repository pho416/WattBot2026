"""Build GENERATION_FAILURE_ATTRIBUTION.csv: one row per unique Stage 14 request (audit only)."""
from __future__ import annotations

import csv
from collections import Counter
from itertools import groupby
import json

import rescore as R
from repro.stage13.raster_eval import SPEC
from repro.stage14 import evaluate as E

RUN, AUDIT = E.DEFAULT_RUN, R.AUDIT
EXP = AUDIT / "experiments"
summary_pp = json.loads((EXP / "RESCORE_PER_POINT.json").read_text())


def per_fig(arm, variant):
    c = Counter()
    for p in summary_pp[arm][variant]:
        c[p["figure_id"]] += p["outcome"] == "correct"
    return c


def load_jsonl(path):
    return [json.loads(l) for l in path.read_text().splitlines() if l] if path.exists() else []


strict = {a: per_fig(a, "D0_strict") for a in ("R0", "R1", "R2", "R3")}
d1 = {a: per_fig(a, "D1_all_format") for a in ("R0", "R1", "R2", "R3")}
d1a1 = {a: per_fig(a, "D1_all_format_plus_prethink") for a in ("R0", "R1", "R2", "R3")}
corrected_r2 = {(r["figure_id"], r["task"]): r for r in load_jsonl(EXP / "E2b_chartverse_mixed_rebalanced.jsonl") + load_jsonl(EXP / "E3_chartverse_p05_recovery.jsonl") if r["status"] == "ok"}
corrected_r3 = {r["figure_id"]: r for r in load_jsonl(EXP / "paddle_fp32_gpu_all18.jsonl")}
npts = {fid: sum(len(r) for _, r in SPEC[fid]["series"].values()) for fid in SPEC}

rows = []
for arm, fname in (("R1", "R1_QWEN_RAW_PREDICTIONS.jsonl"), ("R2", "R2_CHARTVERSE_RAW_PREDICTIONS.jsonl"),
                   ("R3", "R3_PP_CHART2TABLE_RAW_PREDICTIONS.jsonl"), ("R0", None)):
    raw = E.records(RUN / fname) if fname else [r for r in E.records(E.STAGE13 / "RASTER_EXTRACTION_RESULTS.jsonl")
                                                if r["method"] == "deplot"]
    policy = E.read(RUN / "R2_EVALUATION_PROTOCOL.json") if arm == "R2" else E.read(RUN / "EVALUATION_PROTOCOL.json")
    eos = {"R1": {248044}, "R2": {151645, 151643}}.get(arm, set())
    keyed = {}
    for r in raw:
        keyed.setdefault((r["figure_id"], r.get("task", "table")), []).append(r)
    for (fid, task), attempts in keyed.items():
        last = attempts[-1]
        fails = [a for a in attempts if a.get("status", "ok") != "ok"]
        status = last.get("status", "ok")
        ids = last.get("output_token_ids", [])
        completion = E.generation_status(last, policy[task], eos) if arm in ("R1", "R2") else (
            "runtime_failure" if status != "ok" else "table")
        cls, layer, mechanism, visual = "none", "none", "", "evaluated"
        if status != "ok":
            device = "GPU1" if "GPU 1 has" in last.get("error", "") else "GPU0"
            cls, layer, visual = "oom_unrecovered", "runtime/coverage", "not_observed"
            mechanism = (f"CUDA OOM on {device}; own process held all memory (≤0.01 GiB unexplained); "
                         + ("balanced placement left ~0.2-0.5 GiB on GPU1" if arm == "R2" and device == "GPU1" else
                            "native-resolution vision activations"))
        elif ids and set(ids) == {0}:
            cls, layer, visual = "fp16_nan_degenerate", "runtime numerics", "not_observed"
            mechanism = "all-NaN logits from FP16 overflow in language_model.layers.2.mlp (E1); greedy argmax -> token 0 '!'"
        elif arm == "R3":
            cls, layer, visual = "fp16_numerics_degraded", "runtime numerics", "invalidated"
            mechanism = "FP16 forced on sm_75; official example fails in FP16 and matches exactly in FP32 (Test A/B)"
        elif "recovery_protocol_sha256" in last:
            cls, layer, mechanism = "oom_recovered_downscaled", "runtime/coverage", "recovered at <=2 MP input"
        elif completion == "truncated":
            text = last["output_text"]
            cls = "complete_json_then_think_and_budget" if "</think>" in text else "budget_truncated_in_optional_fields"
            layer, mechanism = "parsing/budget", "max_new_tokens reached without EOS; whole output discarded by evaluator"
        elif completion == "unparseable":
            cls, layer = "unparseable", "parsing"
            mechanism = ("invalid JSON numeral (10^k)" if "^" in last.get("output_text", "") else
                         "prose abstention without JSON status")
        elif task in ("evidence", "table") and fid in SPEC and fid != "q511":
            if arm == "R2" and d1[arm][fid] > strict[arm][fid]:
                cls, layer = "format_convention", "scoring"
                mechanism = "tick-index categories or unbound single-series name"
        if arm == "R0" and fid == "P08":
            cls, layer, mechanism = "budget_truncated_after_degeneration", "prediction", "511/512 tokens; degenerate x values from row 1"
        corrected = ""
        if arm == "R2" and (fid, task) in corrected_r2:
            c = corrected_r2[(fid, task)]
            corrected = f"mixed-precision rebalanced rerun: {c['status']}, {c.get('n_tokens')} tokens, eos={c.get('eos')}"
        if arm == "R3" and fid in corrected_r3:
            corrected = "FP32 rerun available (see REVISED_MODEL_COMPARISON.md)"
        scored = task in ("evidence", "table") and fid in SPEC and fid != "q511"
        rows.append({
            "arm": arm, "figure_id": fid, "task": task, "attempts": len(attempts), "failed_attempts": len(fails),
            "final_status": status, "completion": completion, "n_output_tokens": len(ids) if ids else "",
            "longest_identical_token_run": max((len(list(g)) for _, g in groupby(ids)), default=0) if ids else "",
            "failure_class": cls, "effect_layer": layer, "mechanism_evidence": mechanism,
            "visual_correctness": visual, "numeric_points_at_stake": npts[fid] if scored else 0,
            "strict_correct": strict[arm][fid] if scored else "", "d1_format_correct": d1[arm][fid] if scored else "",
            "d1_plus_prethink_correct": d1a1[arm][fid] if scored else "", "corrected_run": corrected,
            "rerun_justified": "yes" if cls in ("oom_unrecovered", "fp16_nan_degenerate", "fp16_numerics_degraded") else "",
        })
with (AUDIT / "GENERATION_FAILURE_ATTRIBUTION.csv").open("w", newline="") as handle:
    writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)
print(len(rows), Counter((r["arm"], r["failure_class"]) for r in rows))
