"""Small controlled pilot: deterministic clause fallback (arm A) vs conditional live P1 + unchanged guard (arm B).

Stage ``generate`` replays the AUTHENTICATED RECORDED failed P0 response of each pilot question (no P0 call is paid again) and makes at most
ONE live P1 call per repair-eligible question through the budgeted ledger. It never reads gold. Context construction and gold-based
evaluation are separate offline steps. Live calls need --live and --i-authorize-paid-calls, and fail closed on any budget/transport problem.
"""
from __future__ import annotations

import argparse
import json
import os
from decimal import Decimal
from pathlib import Path

from wattbot.generation.planner_repair import resolve_conditional_p1_repair
from wattbot.pipeline.dispatch import MODEL, PROVIDER
from wattbot.pipeline.runtime import CPProfileRun
from wattbot.evidence.post_packer.guarded_planner import detect_planner_failure
from wattbot.evidence.post_packer.unified import resolve_prv_planner_queries
from wattbot.generation import planner as pcn
from wattbot.common import digest


def authenticate_recorded_p0(rec: dict, question: str) -> None:
    body = pcn.build_planner_request(MODEL, question, pcn.PLANNER_PRESETS["P0"])
    if digest({**body, "provider": PROVIDER}) != rec["recorded_request_sha256"]:
        raise ValueError("recorded P0 response is not authenticated against the current P0 request")


def plan_row(row: dict, rec: dict) -> dict:
    authenticate_recorded_p0(rec, row["question"])
    p0 = pcn.run_planner(qid=row["id"], question=row["question"], model_id=MODEL, cfg=pcn.PLANNER_PRESETS["P0"],
                         send=lambda b: (200, json.dumps(rec["recorded_response"])))
    diag = detect_planner_failure(question=row["question"], answer_unit=row["answer_unit"], p0_queries=p0["queries"])
    return {"qid": row["id"], "p0_finish_reason": p0.get("finish_reason"), "p0_queries": p0["queries"], "repair_eligible": diag["needs_repair"], "reasons": diag["reasons"]}


def generate(rows: list, recorded: dict, *, out_dir: Path, transport, cap: str, floor: str) -> dict:
    out_dir = Path(out_dir); out_dir.mkdir(parents=True, exist_ok=True)
    run = CPProfileRun(out_dir=out_dir, cap=Decimal(cap), transport=transport, existing_reservation=Decimal(floor))
    results = {}
    for row in rows:
        qid, q, unit = row["id"], row["question"], row["answer_unit"]
        authenticate_recorded_p0(recorded[qid], q)
        p0 = pcn.run_planner(qid=qid, question=q, model_id=MODEL, cfg=pcn.PLANNER_PRESETS["P0"], send=lambda b, r=recorded[qid]: (200, json.dumps(r["recorded_response"])))
        qa, ra = resolve_prv_planner_queries(qid=qid, question=q, answer_unit=unit, p0_queries=p0["queries"])

        def send_p1(body, qid=qid):
            response, _ = run._dispatch(body, qid=qid, stage="planner_p1")
            return 200, json.dumps(response)
        qb, rb = resolve_conditional_p1_repair(qid=qid, question=q, answer_unit=unit, p0_queries=p0["queries"], send_p1=send_p1)
        results[qid] = {"qid": qid, "arm_A_queries": qa, "arm_A_repair": {k: ra.get(k) for k in ("source", "reasons", "final_queries")},
                        "arm_B_queries": qb, "arm_B_repair": rb, "p1_calls": rb["p1"]["calls"]}
        (out_dir / f"pilot_{qid}.json").write_text(json.dumps(results[qid], ensure_ascii=False, indent=1))
    results["_ledger"] = run.ledger.summary()
    return results


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("generate")
    g.add_argument("--manifest", required=True); g.add_argument("--out", required=True)
    g.add_argument("--cap-usd", required=True); g.add_argument("--existing-reservation-usd", required=True)
    g.add_argument("--live", action="store_true"); g.add_argument("--i-authorize-paid-calls", action="store_true")
    a = ap.parse_args(argv)
    if not (a.live and a.i_authorize_paid_calls):
        raise SystemExit("refusing: paid dispatch needs both --live and --i-authorize-paid-calls")
    from wattbot.pipeline.run import http_transport
    key = os.environ.get("OPENROUTER_API_KEY")
    if not key:
        raise SystemExit("OPENROUTER_API_KEY is not set")
    man = json.loads(Path(a.manifest).read_text())
    rows = man["rows"]; recorded = {q: json.loads((Path(a.manifest).parent / p).read_text()) for q, p in man["recorded_p0"].items()}
    res = generate(rows, recorded, out_dir=Path(a.out), transport=http_transport(key), cap=a.cap_usd, floor=a.existing_reservation_usd)
    print(json.dumps(res["_ledger"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
