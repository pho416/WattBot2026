"""Stage 18A offline replay: re-serialize every historical raw M1 response before/after the D1 repair and
score ``answer_value`` with the official Score.py ``row_bits``. No network, no model calls, no checkpoint writes."""
from __future__ import annotations

import csv
import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

import wattbot.generation.native_answer as s15  # noqa: E402
from repro.stage18a.serialization_cases import CASES  # noqa: E402

RUNS = ROOT / "outputs/research"
M1_FILES = [
    "stage15_native_reasoning/stage15_20261126/runs/dev__M1_deepseek_v41_flash_on.jsonl",
    "stage15_native_reasoning/stage15_20261126/runs/independent_validation__M1_deepseek_v41_flash_on.jsonl",
    "stage15_native_reasoning/stage15_20261126/runs/multimodal_compat_rafr_d__M1_deepseek_v41_flash_on.jsonl",
    "stage16_fusion_packing/stage16_20261126/native_runs/arm_A__BD_C2_V__M1.jsonl",
    "stage16_fusion_packing/stage16_20261126/native_runs/arm_D__BD_C2_F_P16v2_dedup__M1.jsonl",
    "stage17_finalization/stage17_20261126/gate1_contract_v2_eval/CONTRACT_V2_RESPONSES.jsonl",
    "stage17_finalization/stage17_20261126/gate2_visual_eval/GATE2_RESPONSES.jsonl",
    "stage17_finalization/stage17_20261126/gate3_ind_val_60q/checkpoint_validate.jsonl",
]


def load_score():
    spec = importlib.util.spec_from_file_location("official_score", ROOT / "data/raw/Score.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main(out_dir: Path) -> None:
    sc = load_score()
    gold = {r["id"]: r for r in csv.DictReader((ROOT / "data/raw/train_QA.csv").open(encoding="utf-8-sig"))}
    orig_norm = s15.normalize_numeric_answer_value
    rows, summary = [], []
    for rel in M1_FILES:
        p = RUNS / rel
        n = changed = improved = regressed = parse_err = 0
        for line in p.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            r = json.loads(line)
            qid = r.get("question_id") or r.get("id") or r.get("qid")
            raw = r.get("raw_content")
            if not raw or qid not in gold:
                continue
            g = gold[qid]
            n += 1
            res = {}
            for tag, fn in (("before", lambda v, q="": v), ("after", orig_norm)):
                s15.normalize_numeric_answer_value = fn
                try:
                    pred = s15.parse_native_answer(raw, g["question"], g["answer_unit"], deterministic_v2=True)
                except Exception:  # noqa: BLE001
                    res[tag] = None
                    continue
                bits = sc.row_bits(g, {"answer_value": pred["answer_value"], "answer_unit": g["answer_unit"], "ref_id": pred["ref_id"],
                                       "ref_url": pred["ref_url"], "supporting_materials": pred["supporting_materials"]})
                res[tag] = (pred["answer_value"], bool(bits["val"]))
            s15.normalize_numeric_answer_value = orig_norm
            if res["before"] is None or res["after"] is None:
                parse_err += 1
                continue
            ch = res["before"][0] != res["after"][0]
            changed += ch
            improved += (not res["before"][1]) and res["after"][1]
            regressed += res["before"][1] and (not res["after"][1])
            if ch or qid in ("q171", "q515"):
                rows.append({"file": rel, "question_id": qid, "gold": g["answer_value"], "before": res["before"][0],
                             "after": res["after"][0], "val_ok_before": res["before"][1], "val_ok_after": res["after"][1]})
        summary.append({"file": rel, "records_replayed": n, "answer_value_changed": changed, "val_improved": improved,
                        "val_regressed": regressed, "parse_errors_both_paths": parse_err})
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "replay_summary.json").write_text(json.dumps({"summary": summary, "changed_or_target_rows": rows}, indent=2), encoding="utf-8")
    # serialization tests CSV
    with (out_dir / "STAGE18A_SERIALIZATION_TESTS.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["case_id", "category", "question", "answer_unit", "input", "expected", "actual", "idempotent_second_pass", "raw_preserved", "pass"])
        for cid, cat, q, u, raw, exp in CASES:
            import json as _j
            c = _j.dumps({"explanation": "e", "answer": "a", "answer_value": raw, "ref_id": ["x"]})
            o = s15.parse_native_answer(c, q, u, deterministic_v2=True)
            c2 = _j.dumps({"explanation": "e", "answer": "a", "answer_value": o["answer_value"], "ref_id": ["x"]})
            o2 = s15.parse_native_answer(c2, q, u, deterministic_v2=True)
            ok = o["answer_value"] == exp and o2["answer_value"] == o["answer_value"] and o["raw_answer_value"] == raw
            w.writerow([cid, cat, q, u, raw, exp, o["answer_value"], o2["answer_value"] == o["answer_value"], o["raw_answer_value"] == raw, ok])
    print(json.dumps(summary, indent=2))
    print(json.dumps(rows, indent=2))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
