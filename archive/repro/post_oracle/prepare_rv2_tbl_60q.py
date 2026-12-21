"""Offline preparation: full 60q matched evaluation of R_v2_tbl vs frozen PRV (zero paid calls).

Builds all 60 R_v2_tbl requests, finds exact-SHA reuse in every existing response store,
and writes a manifest with conservative budget for requests lacking a stored response.
"""
from __future__ import annotations

import csv
import gzip
import json
import sys
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from wattbot.evidence.post_packer.table_descent import _apply_rv2_over_base  # noqa: E402
from wattbot.generation.native_answer import _load_model_pricing, conservative_reservation_usd  # noqa: E402
from wattbot.common import digest  # noqa: E402

MODEL_ID = "deepseek/deepseek-v4.1-flash-1017"
R = ROOT / "outputs/research"
OUT = R / "post_oracle_rv2_s_20261127/rv2_tbl_60q_prep"


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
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

    # Response stores: any jsonl under outputs/research containing request_sha256 + raw_content
    stores: dict[str, str] = {}
    for f in R.rglob("*.jsonl"):
        try:
            with f.open(encoding="utf-8") as fh:
                for l in fh:
                    if '"request_sha256"' in l and '"raw_content"' in l:
                        sha = json.loads(l)["request_sha256"]
                        stores.setdefault(sha, str(f.relative_to(ROOT)))
        except Exception:
            continue

    rows, fresh = [], {}
    for qid in sorted(prv):
        g = train[qid]
        req, rcpt = _apply_rv2_over_base(
            p_built.get(qid, a0[qid]["final_request"]), qid=qid, question=g["question"],
            answer_unit=g.get("answer_unit") or "is_blank",
            visible_node_ids=a0[qid].get("node_ids") or [], v1_rec=v1.get(qid),
            enable_tbl=True, enable_chd=False)
        sp, st = digest(prv[qid]), digest(req)
        changed = sp != st
        rows.append({"question_id": qid, "changed_vs_PRV": changed, "prv_sha": sp[:12], "tbl_sha": st[:12],
                     "prv_response_store": stores.get(sp, ""), "tbl_response_store": stores.get(st, ""),
                     "recovered_nodes": ";".join(rcpt.get("selected_node_ids", [])) if changed else ""})
        for sha, rq, arm in ((sp, prv[qid], "PRV"), (st, req, "R_v2_tbl")):
            if sha not in stores and sha not in fresh:
                wb = len(json.dumps(rq, ensure_ascii=False).encode("utf-8"))
                fresh[sha] = {"request_sha256": sha, "question_id": qid, "arm": arm, "wire_bytes": wb,
                              "reservation_usd": conservative_reservation_usd(wb, 8192, pricing)}
    with (OUT / "RV2_TBL_60Q_REUSE_MAP.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    ch = [r for r in rows if r["changed_vs_PRV"]]
    res_total = sum(Decimal(str(v["reservation_usd"])) for v in fresh.values())
    max_res = max([Decimal(str(v["reservation_usd"])) for v in fresh.values()] or [Decimal(0)])
    est = Decimal(len(fresh)) * Decimal("0.0018")
    summ = {
        "arm": "R_v2_tbl", "questions": len(rows), "changed_vs_PRV": [r["question_id"] for r in ch],
        "exact_reuse_unchanged": sum(1 for r in rows if not r["changed_vs_PRV"] and r["prv_response_store"]),
        "unchanged_without_stored_response": [r["question_id"] for r in rows if not r["changed_vs_PRV"] and not r["prv_response_store"]],
        "changed_with_stored_tbl_response": [r["question_id"] for r in ch if r["tbl_response_store"]],
        "fresh_requests_needed": list(fresh.values()),
        "fresh_request_count": len(fresh),
        "conservative_reservation_sum_usd": f"{res_total:.6f}",
        "est_actual_usd": f"{est:.6f}",
        "sequential_peak_usd": f"{(est + max_res):.6f}",
        "recommended_hard_cap_usd": "0.02",
        "paid_calls": 0,
    }
    for v in summ["fresh_requests_needed"]:
        v["reservation_usd"] = f"{Decimal(str(v['reservation_usd'])):.6f}"
    (OUT / "RV2_TBL_60Q_MANIFEST.json").write_text(json.dumps(summ, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in summ.items() if k != "fresh_requests_needed"}, indent=2))


if __name__ == "__main__":
    main()
