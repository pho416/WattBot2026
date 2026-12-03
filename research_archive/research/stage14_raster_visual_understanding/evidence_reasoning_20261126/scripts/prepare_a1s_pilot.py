"""Create the frozen eight-item A1-S input from cached A1 records only."""
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
ROOT = HERE.parents[3]
FUSION = ROOT / "outputs/research/stage14_raster_visual_understanding/fusion_20261125"
FREEZE = HERE / "frozen/pilot_h1_v2"
protocol = json.loads((FREEZE / "PROTOCOL.json").read_text())
qf = json.loads((FUSION / "frozen/QUESTIONS_FROZEN.json").read_text())["dev"]
selected = protocol["pilot_qids"]["ordered"]
rows = [json.loads(line) for line in (FUSION / "experiments/dev_main.jsonl").read_text().splitlines() if line.strip()]
out = HERE / "experiments/pilot_h1_v2/A1S_evidence.jsonl"
out.parent.mkdir(parents=True, exist_ok=True)
existing = {}
if out.exists():
    existing = {json.loads(line)["qid"]: json.loads(line) for line in out.read_text().splitlines() if line.strip()}
for qid in selected:
    if qid in existing:
        continue
    record_line = next((line for line in (FUSION / "experiments/dev_main.jsonl").read_text().splitlines()
                        if line.strip() and (record := json.loads(line)).get("arm") == "A1" and record.get("qid") == qid), None)
    if record_line is None:
        raise ValueError(f"cached A1 record missing for {qid}")
    source = json.loads(record_line)
    if source.get("status") != "ok":
        raise ValueError(f"cached A1 is not successful for {qid}: {source.get('status')}")
    text, i, parsed = source.get("output_text", ""), 0, None
    decoder = json.JSONDecoder()
    while (i := text.find("{", i)) >= 0:
        try:
            obj, end = decoder.raw_decode(text[i:])
            if isinstance(obj, dict):
                parsed = obj
            i += max(end, 1)
        except json.JSONDecodeError:
            i += 1
    if parsed is None:
        raise ValueError(f"cached A1 JSON not parseable for {qid}")
    evidence = {k: v for k, v in parsed.items() if k not in {"answer", "answer_unit", "answerable"}}
    if any(k in evidence for k in ("answer", "answer_unit", "answerable")):
        raise AssertionError(f"answer fields survived stripping for {qid}")
    row = {"qid": qid, "fig": qf[qid]["fig"], "set": "pilot",
           "source_prediction_sha256": hashlib.sha256(record_line.encode()).hexdigest(),
           "evidence_json": json.dumps(evidence, ensure_ascii=False)}
    with out.open("a") as handle:
        handle.write(json.dumps(row, ensure_ascii=False) + "\n")
    print("prepared", qid)
