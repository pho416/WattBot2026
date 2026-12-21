"""Score fusion arms against QUESTIONS_FROZEN.json (rules frozen with the questions). Audit/research only."""
from __future__ import annotations

from collections import Counter, defaultdict
import json
import re
import statistics
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
QF = json.loads((HERE / "frozen/QUESTIONS_FROZEN.json").read_text())
NUM = re.compile(r"[-+]?\d[\d,]*\.?\d*(?:[eE][-+]?\d+)?")


def norm(s):
    return re.sub(r"[^a-z0-9.∞]+", " ", str(s).casefold()).strip()


def last_json(text):
    text = text.rsplit("</think>", 1)[-1]
    dec, i, found = json.JSONDecoder(), 0, None
    while (i := text.find("{", i)) >= 0:
        try:
            obj, end = dec.raw_decode(text[i:])
            if isinstance(obj, dict) and "answer" in obj:
                found = obj
            i += max(end, 1)
        except json.JSONDecodeError:
            i += 1
    return found


def to_number(v):
    if isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return float(v)
    m = NUM.findall(str(v).replace(",", ""))
    if not m:
        return None
    value = float(m[0])
    s = str(v).lower()
    if re.search(r"\d\s*k\b", s):
        value *= 1e3
    return value


def to_bool(v):
    if isinstance(v, bool):
        return v
    s = norm(v)
    if s in ("true", "yes", "1"):
        return True
    if s in ("false", "no", "0"):
        return False
    return None


def parse(rec):
    """Return (answer, answerable, record_json_or_None, parse_ok)."""
    text = rec.get("output_text", "")
    if rec["arm"] == "D" or rec["arm"].startswith("D_"):
        final = text.rsplit("</think>", 1)[-1].strip()
        return final, "no_chart" not in final.casefold(), None, bool(final)
    obj = last_json(text)
    if obj is None:
        return None, None, None, False
    return obj.get("answer"), obj.get("answerable"), obj, True


def judge(q, answer, answerable):
    t = q["type"]
    if t == "control":
        # Frozen control rule requires both an explicit rejection and no numeric answer.
        rejected = answerable is False or "no_chart" in norm(answer).replace(" ", "_")
        return rejected and to_number(answer) is None
    if answer is None:
        return False
    if t == "bool":
        return to_bool(answer) == q["expected"]
    if t == "cat":
        a = norm(answer)
        names = [norm(x) for x in q.get("aliases", [])] + [norm(q["expected"])]
        return a in names or any(n and (n == a or (len(n) > 2 and re.search(rf"(^| ){re.escape(n)}($| )", a))) for n in names)
    value = to_number(answer)
    if value is None:
        return False
    if t == "range":
        lo, hi = q["expected"]
        return lo <= value <= hi
    return abs(value - q["expected"]) <= q["tol"]


def load(paths):
    recs = []
    for p in paths:
        for line in Path(p).read_text().splitlines():
            r = json.loads(line)
            if r.get("arm") != "A0x":
                recs.append(r)
    return recs


def score(recs, qset):
    Q = QF[qset]
    res = defaultdict(dict)
    for r in recs:
        q = Q[r["qid"]]
        label = r["arm"] + ("+think" if r.get("thinking") else "") + ("+bf16" if r.get("dtype", "fp16") != "fp16" else "")
        if r["status"] != "ok":
            res[label][r["qid"]] = {"correct": False, "status": "runtime_failure"}
            continue
        ans, answerable, obj, ok = parse(r)
        correct = judge(q, ans, answerable)
        res[label][r["qid"]] = {
            "correct": correct, "answer": ans, "answerable": answerable, "parse_ok": ok,
            "false_abstention": q["type"] != "control" and (answerable is False or (r["arm"] == "D" and not answerable)),
            "conflicts": (obj or {}).get("conflicts") or [], "sources": sorted({o.get("source") for o in (obj or {}).get("observations", []) if isinstance(o, dict)} - {None}),
            "n_tokens": r.get("n_tokens"), "seconds": r["seconds"], "eos": r.get("eos")}
    return res


def summarize(res, qset):
    Q = QF[qset]
    pos = [k for k, q in Q.items() if q["type"] != "control"]
    ctl = [k for k, q in Q.items() if q["type"] == "control"]
    rows = {}
    for label, d in res.items():
        covered = set(d)
        expected_pos = [k for k in pos]
        covered_pos = [k for k in pos if k in covered]
        covered_ctl = [k for k in ctl if k in covered]
        rows[label] = {
            "requests_covered": f"{len(covered)}/{len(Q)}",
            "missing_qids": sorted(set(Q) - covered),
            "answer_accuracy_positive": f"{sum(d[k]['correct'] for k in covered_pos)}/{len(covered_pos)} (covered); {sum(d[k]['correct'] for k in covered_pos)}/{len(expected_pos)} (full set)",
            "controls_rejected": f"{sum(d[k]['correct'] for k in covered_ctl)}/{len(covered_ctl)} (covered); {sum(d[k]['correct'] for k in covered_ctl)}/{len(ctl)} (full set)",
            "false_abstention": sum(d[k].get("false_abstention", False) for k in pos if k in d),
            "parse_failures": sum(not d[k].get("parse_ok", True) for k in d),
            "runtime_failures": sum(d[k].get("status") == "runtime_failure" for k in d),
            "conflicts_reported": sum(bool(d[k].get("conflicts")) for k in d),
            "median_seconds": statistics.median(v["seconds"] for v in d.values() if "seconds" in v) if d else None,
            "mean_tokens": round(sum(v.get("n_tokens") or 0 for v in d.values()) / max(len(d), 1), 1)}
    return rows


def paired(res, a, b, qids):
    c, items = Counter(), defaultdict(list)
    for k in qids:
        if k in res.get(a, {}) and k in res.get(b, {}):
            x, y = res[a][k]["correct"], res[b][k]["correct"]
            tag = "both" if x and y else f"only_{a}" if x else f"only_{b}" if y else "neither"
            c[tag] += 1
            items[tag].append(k)
    return {"counts": dict(c), "items": {k: v for k, v in items.items() if not k.startswith("both")}}


if __name__ == "__main__":
    qset, paths = sys.argv[1], sys.argv[2:]
    res = score(load(paths), qset)
    summ = summarize(res, qset)
    for k, v in sorted(summ.items()):
        print(f"{k:22s}", v)
    pos = [k for k, q in QF[qset].items() if q["type"] != "control"]
    pairs = {}
    for a, b in (("A1", "A3t"), ("A1", "A3v"), ("A1", "A2"), ("A2", "A3t"), ("A1", "D"), ("A1", "A0r"), ("A3t", "A3v"),
                 ("A3t", "A3t_corrupt"), ("A3v", "A3v_corrupt"), ("A2", "A2_corrupt"), ("A1", "A1+think"),
                 ("A3v", "A3v+think"), ("A1", "A1+bf16"), ("D", "D+bf16")):
        if a in res and b in res:
            pairs[f"{a}__{b}"] = paired(res, a, b, pos)
            print(a, "vs", b, pairs[f"{a}__{b}"]["counts"], pairs[f"{a}__{b}"]["items"])
    out = HERE / f"experiments/SCORES_{qset}_reconciled.json"
    out.write_text(json.dumps({"summary": summ, "paired": pairs, "per_question": res}, indent=1, ensure_ascii=False, default=str))
