"""Audit-only rescoring under predeclared diagnostic rules. Never writes into the Stage 14 run directory.

Run from the repository root:  PYTHONPATH=. .venv/bin/python -B <audit>/scripts/rescore.py
"""
from __future__ import annotations

from bisect import bisect_left
from collections import Counter
import json
from math import log10
from pathlib import Path
import re

from repro.stage13.raster_eval import SPEC
from repro.stage14 import evaluate as E

AUDIT = Path(__file__).resolve().parents[1]
RUN = E.DEFAULT_RUN
CONTINUOUS = [fid for fid in SPEC if not SPEC[fid].get("categorical") and fid != "q511"]
STRING = re.compile(r'("(?:[^"\\]|\\.)*")')
POWER = re.compile(r'(?<![\w.])(\d+(?:\.\d+)?)\^(-?\d+)(?![\w.])')
BARE = re.compile(r'([\[,]\s*)([A-Za-z0-9_.+\-×]*[A-Za-z_×][A-Za-z0-9_.+\-×]*)(\s*(?=[\],]))')
LITERALS = {"true", "false", "null"}


def schema(candidate):
    keys = set(E.obj(candidate))
    return keys & {"is_chart", "status"} or {"chart_type", "axes", "series"} <= keys


def outside_strings(text, function):
    parts = STRING.split(text)
    return "".join(part if i % 2 else function(part) for i, part in enumerate(parts))


def repair(text, pre_think=False):
    """D1a. Returns (object, steps) or ({}, steps). D1a+ (pre_think) retries on the text before </think>."""
    if pre_think and "</think>" in text:
        result, steps = repair(text, False)
        if result:
            return result, steps
        result, steps = _repair(text.split("</think>", 1)[0])
        return result, steps + (["pre_think_json"] if result else [])
    return _repair(text.rsplit("</think>", 1)[-1])


def _repair(text):
    start = text.find("{")
    if start < 0:
        return {}, []
    body = text[start:]
    steps = []
    fixed = outside_strings(body, lambda s: POWER.sub(lambda m: repr(float(m[1]) ** int(m[2])), s))
    if fixed != body:
        steps.append("power_literal")
    quoted = fixed
    while True:
        new = outside_strings(quoted, lambda s: BARE.sub(
            lambda m: m[0] if m[2] in LITERALS or E.NUM.fullmatch(m[2]) else f'{m[1]}"{m[2]}"{m[3]}', s))
        if new == quoted:
            break
        quoted = new
    if quoted != fixed:
        steps.append("quote_bare_tokens")
    decoder = json.JSONDecoder()
    try:
        candidate, _ = decoder.raw_decode(quoted)
        if schema(candidate):
            return candidate, steps
    except json.JSONDecodeError:
        pass
    # longest prefix ending before a depth-1 comma
    depth, in_string, escape, cuts = 0, False, False, []
    for i, ch in enumerate(quoted):
        if in_string:
            escape = ch == "\\" and not escape
            if ch == '"' and not escape:
                in_string = False
            continue
        if ch == '"':
            in_string = True
        elif ch in "{[":
            depth += 1
        elif ch in "}]":
            depth -= 1
        elif ch == "," and depth == 1:
            cuts.append(i)
    for cut in reversed(cuts):
        try:
            candidate = json.loads(quoted[:cut] + "}")
        except json.JSONDecodeError:
            continue
        if schema(candidate):
            return candidate, steps + ["truncate_to_complete_fields"]
    return {}, steps


def resolve_ticks(fid, result, series):
    """D1b."""
    if fid not in SPEC or not SPEC[fid].get("categorical"):
        return series, False
    ticks = E.items(E.obj(E.obj(result.get("axes")).get("x")).get("ticks"))
    if not ticks or not all(isinstance(t, str) and E.number(t) is None for t in ticks):
        return series, False
    changed, out = False, []
    for item in series:
        pts = E.items(item.get("points"))
        xs = [p[0] for p in pts if isinstance(p, list) and len(p) == 2]
        if xs and all(isinstance(x, (int, float)) and float(x).is_integer() and 0 <= x < len(ticks) for x in xs):
            item = {**item, "points": [[ticks[int(p[0])], p[1]] for p in pts]}
            changed = True
        out.append(item)
    return out, changed


def interpolate(fid, pred, x):
    """D2: piecewise-linear model-implied value; None if outside range or ambiguous."""
    coord = (lambda v: log10(v) if v and v > 0 else None) if fid == "P01" else (lambda v: v)
    pts = sorted((coord(E.number(px)), py) for px, py in pred if E.number(px) is not None)
    pts = [(a, b) for a, b in pts if a is not None]
    xs = [a for a, _ in pts]
    target = coord(x)
    if len(pts) < 2 or target is None or not xs[0] < target < xs[-1]:
        return None
    if xs.count(target) > 1:
        return None
    i = bisect_left(xs, target)
    if i < len(xs) and xs[i] == target:
        return pts[i][1]
    (x0, y0), (x1, y1) = pts[i - 1], pts[i]
    if x0 == x1:
        return None
    return y0 + (y1 - y0) * (target - x0) / (x1 - x0)


def numeric(fid, series, table, positional_all, interp):
    """Copy of evaluate.numeric() with the D1c and D2 switches; default switches reproduce D0."""
    spec = SPEC[fid]
    out, used = [], set()
    for name, (_, reference) in spec["series"].items():
        index = E.bind(name, series)
        named = index is not None
        if not named and (table or positional_all) and len(spec["series"]) == len(series) == 1 and fid != "P05":
            index = 0
        pred = E.points(series[index]) if index is not None and index not in used else []
        if index is not None:
            used.add(index)
        aligned = E.align(fid, reference, pred)
        for i, (x, y) in enumerate(reference):
            tol = (1e-9 if spec.get("exact") else spec["rel_tol"] * abs(y) if spec.get("rel_tol")
                   else 0.05 * (3 if fid == "P06" and name == "Industry Average" else spec["span"]))
            found = pred[aligned[i]] if i in aligned else None
            outcome = "missing" if found is None else "correct" if abs(found[1] - y) <= tol else "wrong_y"
            via = "strict"
            if outcome == "missing" and interp and fid in CONTINUOUS and pred:
                value = interpolate(fid, pred, x)
                if value is not None:
                    outcome = "correct" if abs(value - y) <= tol else "wrong_y"
                    via, found = "interpolated_model_implied", [x, value]
            out.append({"series": name, "reference": [x, y], "prediction": found, "outcome": outcome, "via": via,
                        "binding": "named" if named else "positional" if index is not None else "unbound"})
    return out


def latest(arm):
    if arm == "R0":
        rows = [r for r in E.records(E.STAGE13 / "RASTER_EXTRACTION_RESULTS.jsonl") if r["method"] == "deplot"]
    else:
        rows = E.records(RUN / E.RAW_FILES[arm])
    return {(r["figure_id"], r.get("task", "table")): r for r in rows}


def series_for(arm, fid, rec, policy, eos, json_fix, ticks, pre_think=False):
    """Returns (series, result, notes)."""
    notes = []
    if arm in ("R0", "R3"):
        text = rec.get("output_text", "")
        if arm == "R3":
            paddle = E.obj(rec["structured_result"])
            text = E.obj(paddle.get("res", paddle)).get("result", "")
        return E.table_series(text), {}, notes
    status = E.generation_status(rec, policy["evidence"], eos)
    notes.append(status)
    result = E.answer(rec["output_text"]) if status == "parsed" else {}
    if json_fix and not schema(result):
        result, steps = repair(rec["output_text"], pre_think)
        notes += ["repair:" + "+".join(steps) if result else "repair_failed"]
    series = [E.obj(s) for s in E.items(result.get("series"))]
    if ticks:
        series, changed = resolve_ticks(fid, result, series)
        if changed:
            notes.append("tick_index_resolved")
    return series, result, notes


VARIANTS = {
    "D0_strict": dict(json_fix=False, ticks=False, positional_all=False, interp=False),
    "D1a_json_repair": dict(json_fix=True, ticks=False, positional_all=False, interp=False),
    "D1b_tick_index": dict(json_fix=False, ticks=True, positional_all=False, interp=False),
    "D1c_symmetric_positional": dict(json_fix=False, ticks=False, positional_all=True, interp=False),
    "D1_all_format": dict(json_fix=True, ticks=True, positional_all=True, interp=False),
    "D1_D2_interpolated": dict(json_fix=True, ticks=True, positional_all=True, interp=True),
    "D2_only_interpolated": dict(json_fix=False, ticks=False, positional_all=False, interp=True),
    # Amendment A1 (added after observing R2 P10; reported separately): JSON emitted before a later </think>.
    "D1_all_format_plus_prethink": dict(json_fix=True, ticks=True, positional_all=True, interp=False, pre_think=True),
    "D1_D2_plus_prethink": dict(json_fix=True, ticks=True, positional_all=True, interp=True, pre_think=True),
}


def main():
    report, per_point = {}, {}
    for arm in ("R0", "R1", "R2", "R3"):
        recs = latest(arm)
        proto_file = RUN / f"{arm}_EVALUATION_PROTOCOL.json"
        policy = E.read(proto_file if proto_file.exists() else RUN / "EVALUATION_PROTOCOL.json")
        runtime = E.read(RUN / f"{arm}_RUNTIME.json") if (RUN / f"{arm}_RUNTIME.json").exists() else {}
        eos_v = runtime.get("generation_config", {}).get("eos_token_id")
        eos = set(eos_v if isinstance(eos_v, list) else [eos_v])
        task = "table" if arm in ("R0", "R3") else "evidence"
        for vname, v in VARIANTS.items():
            counts, executed_total, rows = Counter(), 0, []
            for fid in SPEC:
                if fid == "q511":
                    continue
                rec = recs.get((fid, task))
                n_ref = sum(len(r) for _, r in SPEC[fid]["series"].values())
                if rec is None or rec.get("status", "ok") != "ok":
                    counts["not_executed"] += n_ref
                    rows += [{"figure_id": fid, "outcome": "not_executed"}] * n_ref
                    continue
                executed_total += n_ref
                series, _, notes = series_for(arm, fid, rec, policy, eos, v["json_fix"], v["ticks"], v.get("pre_think", False))
                for p in numeric(fid, series, task == "table", v["positional_all"], v["interp"]):
                    counts[p["outcome"]] += 1
                    counts["correct_via_interpolation"] += p["outcome"] == "correct" and p["via"] != "strict"
                    rows.append({"figure_id": fid, **p, "notes": notes})
            report.setdefault(arm, {})[vname] = {
                "correct": counts["correct"], "of_executed": executed_total, "of_full_74": 74,
                "wrong_y": counts["wrong_y"], "missing": counts["missing"], "not_executed": counts["not_executed"],
                "correct_via_interpolation": counts["correct_via_interpolation"],
                "conditional_recall": round(counts["correct"] / executed_total, 3) if executed_total else None,
                "full_coverage_recall": round(counts["correct"] / 74, 3),
                "precision_on_aligned": round(counts["correct"] / (counts["correct"] + counts["wrong_y"]), 3)
                if counts["correct"] + counts["wrong_y"] else None,
            }
            per_point.setdefault(arm, {})[vname] = rows
    # paired comparisons on identical references under each variant
    pairs = {}
    for vname in VARIANTS:
        for a, b in (("R1", "R2"), ("R1", "R0"), ("R1", "R3"), ("R2", "R0")):
            c = Counter()
            for pa, pb in zip(per_point[a][vname], per_point[b][vname], strict=True):
                ca, cb = pa["outcome"] == "correct", pb["outcome"] == "correct"
                c["both" if ca and cb else f"only_{a}" if ca else f"only_{b}" if cb else "neither"] += 1
            pairs.setdefault(vname, {})[f"{a}_vs_{b}"] = dict(c)
    (AUDIT / "experiments").mkdir(exist_ok=True)
    (AUDIT / "experiments/RESCORE_SUMMARY.json").write_text(json.dumps({"variants": report, "paired": pairs}, indent=1))
    (AUDIT / "experiments/RESCORE_PER_POINT.json").write_text(json.dumps(per_point, indent=1, ensure_ascii=False))
    for arm, variants in report.items():
        for vname, s in variants.items():
            print(arm, f"{vname:26s}", f"{s['correct']:2d}/{s['of_executed']} exec  {s['correct']:2d}/74 full",
                  "wrong", s["wrong_y"], "miss", s["missing"], "notexec", s["not_executed"], "interp", s["correct_via_interpolation"])
    for k in ("D0_strict", "D1_all_format", "D1_all_format_plus_prethink", "D1_D2_plus_prethink"):
        print(k, json.dumps(pairs[k]))


if __name__ == "__main__":
    main()
