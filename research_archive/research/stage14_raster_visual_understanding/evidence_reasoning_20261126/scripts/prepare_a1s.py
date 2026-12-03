"""Strip the existing A1 final-answer fields for an A1-S text-only replay."""
import hashlib
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[5]
FUSION = ROOT / "outputs/research/stage14_raster_visual_understanding/fusion_20261125"

for qset, source_name, out_name in (
    ("dev", "dev_main.jsonl", "A1S_evidence_dev.jsonl"),
    ("holdout", "holdout_final.jsonl", "A1S_evidence_oldholdout_diagnostic.jsonl"),
):
    src = FUSION / "experiments" / source_name
    dst = pathlib.Path(sys.argv[1]) / out_name
    rows = []
    for line in src.read_text().splitlines():
        rec = json.loads(line)
        if rec.get("arm") != "A1" or rec.get("status") != "ok":
            continue
        text, i, parsed = rec.get("output_text", ""), 0, None
        while (i := text.find("{", i)) >= 0:
            try:
                obj, end = json.JSONDecoder().raw_decode(text[i:])
                if isinstance(obj, dict):
                    parsed = obj
                i += max(end, 1)
            except json.JSONDecodeError:
                i += 1
        if parsed is None:
            raise ValueError(f"Unparseable cached A1: {qset}/{rec['qid']}")
        evidence = {k: v for k, v in parsed.items() if k not in {"answer", "answer_unit", "answerable"}}
        rows.append({"qid": rec["qid"], "fig": rec["fig"], "set": qset,
                     "source_prediction_sha256": hashlib.sha256(line.encode()).hexdigest(),
                     "evidence_json": json.dumps(evidence, ensure_ascii=False)})
    dst.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows))
    print(qset, len(rows), dst)
