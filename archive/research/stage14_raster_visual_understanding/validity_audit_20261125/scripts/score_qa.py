"""Score Test C QA runs with the parse rule frozen in experiments/QA_FREEZE.json (audit only)."""
import json
import re
from pathlib import Path

import rescore as R
from repro.stage14 import evaluate as E

EXP = R.AUDIT / "experiments"
FREEZE = json.loads((EXP / "QA_FREEZE.json").read_text())
Q = {q["id"]: q for q in FREEZE["questions"]}
NUMBER = re.compile(r"[-+]?\d+(?:\.\d+)?")


def final_answer(text):
    return text.rsplit("</think>", 1)[-1].strip()


def judge(qid, text, complete):
    q, final = Q[qid], final_answer(text)
    if not complete:
        return {"final_answer": final[-200:], "parsed": None, "correct": False, "status": "incomplete (budget/time)"}
    if q["expected"] == "NO_CHART":
        ok = "no_chart" in final.casefold()
        return {"final_answer": final[-200:], "parsed": "NO_CHART" if ok else final[-80:], "correct": ok, "status": "scored"}
    nums = NUMBER.findall(final.replace(",", ""))
    value = float(nums[-1]) if nums else None
    ok = value is not None and abs(value - q["expected"]) <= q["tolerance"]
    return {"final_answer": final[-200:], "parsed": value, "correct": ok, "status": "scored"}


def extraction_derived():
    """Answers read deterministically from saved Stage 14 extractions (D1 format rules, no new inference)."""
    out = {}
    lookups = {"QA_P07_redpajama": ("P07", "mean", "RedPajama-3B"), "QA_P09_eps2_final": ("P09", "2", "last"),
               "QA_P09_eps5_end": ("P09", "5", "last_x"), "QA_P08_power_37": ("P08", "power", 37)}
    for arm in ("R1", "R2"):
        recs = R.latest(arm)
        policy = E.read(E.DEFAULT_RUN / ("R2_EVALUATION_PROTOCOL.json" if arm == "R2" else "EVALUATION_PROTOCOL.json"))
        eos = {"R1": {248044}, "R2": {151645, 151643}}[arm]
        for qid, (fid, name, key) in lookups.items():
            series, _, _ = R.series_for(arm, fid, recs[(fid, "evidence")], policy, eos, True, True, True)
            index = E.bind(name, series)
            index = 0 if index is None and len(series) == 1 else index
            pts = E.points(series[index]) if index is not None else []
            value = None
            if pts and key == "last":
                value = max(pts, key=lambda p: E.number(p[0]) or -1)[1]
            elif pts and key == "last_x":
                value = max(E.number(p[0]) for p in pts if E.number(p[0]) is not None)
            elif pts and isinstance(key, str):
                value = next((y for x, y in pts if E.norm(x) == E.norm(key)), None)
            elif pts:
                value = R.interpolate(fid, pts, key)
                exact = [y for x, y in pts if E.number(x) == key]
                value = exact[0] if len(exact) == 1 else value
            ok = value is not None and abs(value - Q[qid]["expected"]) <= Q[qid]["tolerance"]
            out.setdefault(arm, {})[qid] = {"value": value, "correct": ok}
        # P08 drop time: first x where the series falls below 40.5 W after exceeding 41 W
        series, _, _ = R.series_for(arm, "P08", recs[("P08", "evidence")], policy, eos, True, True, True)
        pts = sorted((E.number(x), y) for x, y in E.points(series[0]))
        high = False
        drop = None
        for x, y in pts:
            high = high or y >= 41
            if high and y < 40.5:
                drop = x
                break
        out[arm]["QA_P08_drop_time"] = {"value": drop, "correct": drop is not None and abs(drop - 23.0) <= 1.0,
                                        "note": "first emitted vertex below 40.5 W after the high plateau"}
        out[arm]["QA_N03_control"] = {"value": "saved classification is_chart", "correct": None}
    return out


def main():
    runs = {}
    for name, label in (("E4_chartverse_official_qa.jsonl", "ChartVerse_official_QA"),
                        ("E4_qwen_direct_qa.jsonl", "Qwen_direct_QA")):
        path = EXP / name
        if not path.exists():
            continue
        for line in path.read_text().splitlines():
            r = json.loads(line)
            complete = r["status"] == "ok" and r.get("eos", False)
            runs.setdefault(label, {})[r["question_id"]] = {
                **judge(r["question_id"], r.get("output_text", ""), complete),
                "n_tokens": r.get("n_tokens"), "eos": r.get("eos"), "seconds": round(r["seconds"], 1),
                "nonfinite_steps": r.get("probe", {}).get("nonfinite_steps", 0)}
    derived = extraction_derived()
    summary = {label: f"{sum(v['correct'] for v in d.values())}/{len(d)}" for label, d in runs.items()}
    summary.update({f"{arm}_extraction_derived": f"{sum(bool(v['correct']) for k, v in d.items() if k != 'QA_N03_control')}/5"
                    for arm, d in derived.items()})
    return {"freeze_sha256_note": "experiments/QA_FREEZE.json frozen before inference", "runs": runs,
            "extraction_derived": derived, "summary": summary}


if __name__ == "__main__":
    print(json.dumps(main(), indent=1)[:4000])
