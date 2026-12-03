"""Dispatch the single fresh R_v2_tbl 60q request (hard cap $0.02) and score the full 60q arm vs frozen PRV."""
from __future__ import annotations

import csv
import gzip
import importlib.util
import json
import re
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from repro.post_oracle.run_rv2_s_offline_gates import _apply_rv2_over_base  # noqa: E402
from repro.stage15.stage15_runner import (  # noqa: E402
    ModelResponseError, Stage15BudgetLedger, _load_model_pricing, _load_openrouter_key,
    conservative_reservation_usd, parse_native_answer)
from repro.stage17.submit_pipeline import METADATA_CSV, OPENROUTER_URL, load_metadata_index, validate_and_ground_citations  # noqa: E402
from wattbot.common import digest  # noqa: E402

MODEL_ID = "deepseek/deepseek-v4.1-flash-1017"
R = ROOT / "outputs/research"
OUT = R / "post_oracle_rv2_s_20261127/rv2_tbl_60q_prep"
SCREEN_STORE = "post_oracle_rv2_s_20261127/rv2_matched_screening_20261127/RV2_SCREENING_RESPONSES.jsonl"
HARD_CAP = Decimal("0.02")


def main() -> None:
    pricing = _load_model_pricing(MODEL_ID)
    train = {r["id"]: r for r in csv.DictReader((ROOT / "data/raw/train_QA.csv").open(encoding="utf-8-sig"))}
    a0 = {}
    for p in (R / "stage18_closure_20261127/built_requests_60q_A_vs_B5.jsonl.gz", R / "stage18_rafr_reconciliation_20261127/built_prod_rafr_triggered.jsonl.gz"):
        for l in gzip.open(p, "rt", encoding="utf-8"):
            r = json.loads(l)
            if r["arm"] == "B5":
                a0[r["question_id"]] = r
    p_built = {}
    for l in gzip.open(R / "post_oracle_dev_20261127/built_targeted_PR_requests.jsonl.gz", "rt", encoding="utf-8"):
        r = json.loads(l)
        if r["arm"] == "P":
            p_built[r["question_id"]] = r["final_request"]
    prv = {}
    for l in gzip.open(R / "post_oracle_prv_20261127/built_60q_PRV_requests.jsonl.gz", "rt", encoding="utf-8"):
        r = json.loads(l)
        prv[r["question_id"]] = r["final_request"]
    v1 = {r["question_id"]: r for r in json.loads((R / "post_oracle_dev_20261127/v1_visual_receipts/v1_eval_outputs.json").read_text())}
    tbl = {}
    for qid in sorted(prv):
        g = train[qid]
        tbl[qid], _ = _apply_rv2_over_base(
            p_built.get(qid, a0[qid]["final_request"]), qid=qid, question=g["question"],
            answer_unit=g.get("answer_unit") or "is_blank",
            visible_node_ids=a0[qid].get("node_ids") or [], v1_rec=v1.get(qid), enable_tbl=True, enable_chd=False)

    def load_stores() -> dict:
        d = {}
        for f in R.rglob("*.jsonl"):
            try:
                for l in f.open(encoding="utf-8"):
                    if '"request_sha256"' in l and '"raw_content"' in l:
                        rec = json.loads(l)
                        rec["_store"] = str(f.relative_to(R))
                        d.setdefault(rec["request_sha256"], rec)
            except Exception:
                continue
        return d

    stores = load_stores()
    need = [(q, tbl[q]) for q in sorted(prv) if digest(tbl[q]) not in stores]
    print("fresh requests needed:", [q for q, _ in need], flush=True)
    assert len(need) <= 1
    resp_path = OUT / "RV2_TBL_60Q_FRESH_RESPONSES.jsonl"
    api_key = _load_openrouter_key() if need else None
    ledger = Stage15BudgetLedger(path=OUT / "RV2_TBL_60Q_BUDGET_LEDGER.json", hard_cap=HARD_CAP)
    for qid, rq in need:
        sha = digest(rq)
        wire = json.dumps(rq, ensure_ascii=False).encode("utf-8")
        res = conservative_reservation_usd(len(wire), 8192, pricing)
        eno = ledger.reserve(arm_id="rv2_tbl_60q", cohort="rv2_tbl_60q", question_id=qid, model_id=MODEL_ID,
                             request_sha256=sha, wire_bytes=len(wire), max_tokens=8192, reserved_usd=res)
        t0 = time.perf_counter()
        req = urllib.request.Request(OPENROUTER_URL, data=wire, method="POST", headers={
            "Authorization": f"Bearer {api_key}", "Content-Type": "application/json",
            "HTTP-Referer": "https://wattbot2026.local", "X-Title": "WattBot2026-Rv2tbl-60q"})
        try:
            with urllib.request.urlopen(req, timeout=180) as resp:
                raw = resp.read()
        except urllib.error.HTTPError as e:
            ledger.settle(eno, status="cancelled" if e.code in (400, 404, 422) else "uncertain",
                          meta={"http_status": e.code, "error": e.read().decode("utf-8", "replace")[:400]})
            raise
        except Exception as e:
            ledger.settle(eno, status="uncertain", meta={"error": repr(e)})
            raise
        el = round(time.perf_counter() - t0, 2)
        data = json.loads(raw.decode("utf-8"))
        ch = (data.get("choices") or [{}])[0]
        usage = data.get("usage") or {}
        pt, ct = int(usage.get("prompt_tokens") or 0), int(usage.get("completion_tokens") or 0)
        actual = (Decimal(str(usage["cost"])) if usage.get("cost") is not None
                  else Decimal(pt) * pricing["prompt_per_token"] + Decimal(ct) * pricing["completion_per_token"]).quantize(Decimal("0.000000001"))
        prov = data.get("provider") or "unknown"
        ledger.settle(eno, status="completed", actual_cost_usd=actual,
                      meta={"prompt_tokens": pt, "completion_tokens": ct, "provider": prov, "finish_reason": ch.get("finish_reason"), "latency_s": el})
        rec = {"request_sha256": sha, "question_id": qid, "arms": ["R_v2_tbl"], "provider": prov,
               "finish_reason": ch.get("finish_reason"), "prompt_tokens": pt, "completion_tokens": ct,
               "actual_cost_usd": f"{actual:.9f}", "latency_seconds": el,
               "raw_content": (ch.get("message") or {}).get("content") or ""}
        with resp_path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
        print(f"{qid} prov={prov} cost=${actual:.6f}", flush=True)
    stores = load_stores()

    spec = importlib.util.spec_from_file_location("official_score", ROOT / "data/raw/Score.py")
    sc = importlib.util.module_from_spec(spec); spec.loader.exec_module(sc)
    meta = load_metadata_index(METADATA_CSV)
    rx = re.compile(r"\[ref_id=([A-Za-z0-9_.-]+)\]")

    def ev(qid, rq):
        g = train[qid]
        rr = stores[digest(rq)]
        try:
            p = parse_native_answer(rr["raw_content"], g["question"], g["answer_unit"], deterministic_v2=True)
        except ModelResponseError:
            p = {"answer": "is_blank", "answer_value": "is_blank", "answer_unit": g["answer_unit"], "ref_id": "is_blank", "ref_url": "is_blank", "supporting_materials": "is_blank", "explanation": ""}
        p, _ = validate_and_ground_citations(p, visible_refs=set(rx.findall(rq["messages"][1]["content"])), metadata_index=meta)
        b = sc.row_bits(g, {**p, "answer_unit": g["answer_unit"]})
        _, _, f1 = sc.ref_prf(g["ref_id"], p["ref_id"])
        s = round(0.75 * float(b["val"]) + 0.20 * float(b["ref"]) + 0.05 * float(b["na"]), 4)
        fa = (not sc.is_blank(g["answer_value"])) and sc.is_blank(p["answer_value"])
        return {"score": s, "val": bool(b["val"]), "f1": round(float(f1), 4), "fa": fa, "pred": p["answer_value"], "store": rr["_store"]}

    rows = []
    for qid in sorted(prv):
        a, b = ev(qid, prv[qid]), ev(qid, tbl[qid])
        rows.append({"question_id": qid, "changed": digest(prv[qid]) != digest(tbl[qid]),
                     "PRV_score": a["score"], "PRV_val": a["val"], "PRV_pred": a["pred"], "PRV_f1": a["f1"],
                     "tbl_score": b["score"], "tbl_val": b["val"], "tbl_pred": b["pred"], "tbl_f1": b["f1"],
                     "tbl_store": b["store"], "delta": round(b["score"] - a["score"], 4),
                     "ans_regression": a["val"] and not b["val"], "fa_prv": a["fa"], "fa_tbl": b["fa"]})
    n = len(rows)

    def agg(rs, key):
        return round(sum(r[key] for r in rs) / len(rs), 4)

    reused = {r["question_id"] for r in rows if r["tbl_store"] == SCREEN_STORE.replace("post_oracle_rv2_s_20261127/", "post_oracle_rv2_s_20261127/")}
    fresh_q = {q for q, _ in need}
    excl = [r for r in rows if r["question_id"] not in reused]
    summ = {
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "PRV_official": agg(rows, "PRV_score"), "R_v2_tbl_official": agg(rows, "tbl_score"),
        "delta": round(agg(rows, "tbl_score") - agg(rows, "PRV_score"), 4),
        "PRV_acc": f"{sum(r['PRV_val'] for r in rows)}/{n}", "tbl_acc": f"{sum(r['tbl_val'] for r in rows)}/{n}",
        "false_abs_PRV": sum(r["fa_prv"] for r in rows), "false_abs_tbl": sum(r["fa_tbl"] for r in rows),
        "changed_questions": [r["question_id"] for r in rows if r["changed"]],
        "answer_regressions": [r["question_id"] for r in rows if r["ans_regression"]],
        "wins": [(r["question_id"], r["delta"]) for r in rows if r["delta"] > 0.001],
        "losses": [(r["question_id"], r["delta"]) for r in rows if r["delta"] < -0.001],
        "q004_PRV_vs_tbl": [r for r in rows if r["question_id"] == "q004"][0]["PRV_pred"] + "->" + str([r for r in rows if r["question_id"] == "q004"][0]["tbl_pred"]),
        "reused_screening_questions": sorted(reused), "fresh_questions": sorted(fresh_q),
        "sensitivity_excluding_reused_screening": {"n": len(excl), "PRV": agg(excl, "PRV_score"), "tbl": agg(excl, "tbl_score")},
        "ledger": ledger.summary(),
    }
    with (OUT / "RV2_TBL_60Q_PAIRED.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    (OUT / "RV2_TBL_60Q_SUMMARY.json").write_text(json.dumps(summ, indent=2), encoding="utf-8")
    print(json.dumps(summ, indent=2))


if __name__ == "__main__":
    main()
