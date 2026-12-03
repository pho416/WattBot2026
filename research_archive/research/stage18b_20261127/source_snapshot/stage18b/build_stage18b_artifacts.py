"""Stage 18B offline artifact builder: historical planner receipts, bounded pilot manifest (NOT dispatched),
and ECLL shadow demonstrations. No network, no model calls, no checkpoint/ledger writes outside --out-dir."""
from __future__ import annotations

import copy
import csv
import json
import sys
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from repro.stage15.stage15_runner import _load_model_pricing, conservative_reservation_usd  # noqa: E402
from repro.stage18b.demand_manifest import build_demand_manifest  # noqa: E402
from repro.stage18b.evidence_ledger import build_evidence_ledger, lineage_from_historical_trace  # noqa: E402
from repro.stage18b.planner_controls import PLANNER_PRESETS, build_planner_request  # noqa: E402
from wattbot.common import digest  # noqa: E402

G3 = ROOT / "outputs/research/stage17_finalization/stage17_20261126/gate3_ind_val_60q"
MODEL = "deepseek/deepseek-v4.1-flash-1017"
DEMO_QIDS = ["q029", "q221", "q252", "q052", "q171", "q515"]


def load_gold_free_questions() -> dict[str, dict]:
    return {r["id"]: r for r in csv.DictReader((ROOT / "data/raw/train_QA.csv").open(encoding="utf-8-sig"))}


def historical_receipts():
    qs = load_gold_free_questions()
    plan = {}
    for line in (G3 / "planner_cache_validate.jsonl").read_text().splitlines():
        r = json.loads(line)
        plan[r["question_id"]] = r["planner_queries"]
    led = json.loads((G3 / "ledger_validate.json").read_text())
    pl = {e["question_id"]: e for e in led["entries"] if "planner" in e["arm_id"]}
    rows = []
    for qid in sorted(plan):
        q = qs[qid]["question"]
        fb = len(plan[qid]) == 1 and plan[qid][0].strip() == q.strip()
        e = pl[qid]
        ct = int(e["completion_tokens"])
        cls = ("fallback_completion_budget_exhausted" if fb and ct == 256 else
               "fallback_below_budget_cause_unresolved" if fb else
               "success_hit_256_cap_array_complete" if ct == 256 else "success")
        rows.append({
            "question_id": qid, "planner_config": "P0_historical_stage17", "planner_mode": "live_generated",
            "query_count": len(plan[qid]), "literal_question_fallback": fb, "completion_tokens": ct,
            "prompt_tokens": e["prompt_tokens"], "hit_256_cap": ct == 256, "classification": cls,
            "reasoning_param_sent": "omitted", "max_tokens_sent": e["max_tokens"],
            "finish_reason": "not_persisted", "raw_response_available": False,
            "schema_validation_status": "not_persisted", "response_id": "not_persisted",
            "request_sha256": e["request_sha256"], "actual_cost_usd": e["actual_cost_usd"],
        })
    return rows


def pilot(rows, out: Path):
    qs = load_gold_free_questions()
    exhausted = [r["question_id"] for r in rows if r["classification"] == "fallback_completion_budget_exhausted"]
    sub = [r["question_id"] for r in rows if r["classification"] == "fallback_below_budget_cause_unresolved"]
    pref_sub = [q for q in ("q149", "q156", "q515") if q in sub]
    succ = [r["question_id"] for r in rows if r["classification"] == "success" and r["query_count"] >= 2]
    pref_succ = [q for q in ("q008", "q009") if q in succ] + [q for q in succ if q not in ("q008", "q009")][:2]
    chosen = exhausted[:3] + pref_sub + pref_succ
    assert len(chosen) == 10 and len(set(chosen)) == 10, chosen
    pricing = _load_model_pricing(MODEL)
    cat = {q: "token_exhausted_fallback" for q in exhausted[:3]}
    cat.update({q: "sub256_fallback_unresolved_cause" for q in pref_sub})
    cat.update({q: "successful_control" for q in pref_succ})
    hist = {r["question_id"]: r for r in rows}
    reqs, budget = [], []
    tot_res = {k: Decimal(0) for k in ("P1", "P2")}
    for qid in chosen:
        for name in ("P1", "P2"):
            body = build_planner_request(MODEL, qs[qid]["question"], PLANNER_PRESETS[name])
            wire = len(json.dumps(body, ensure_ascii=False).encode("utf-8"))
            res = conservative_reservation_usd(wire, PLANNER_PRESETS[name].max_tokens, pricing)
            exp = (Decimal(hist[qid]["prompt_tokens"]) * pricing["prompt_per_token"]
                   + Decimal(PLANNER_PRESETS[name].max_tokens) * pricing["completion_per_token"]).quantize(Decimal("0.000000001"))
            tot_res[name] += res
            reqs.append({"question_id": qid, "category": cat[qid], "planner_config": name, "request_sha256": digest(body),
                         "wire_bytes": wire, "max_tokens": PLANNER_PRESETS[name].max_tokens,
                         "reasoning": body.get("reasoning"), "request_body": body})
            budget.append({"question_id": qid, "category": cat[qid], "planner_config": name, "wire_bytes": wire,
                           "conservative_reservation_usd": str(res), "upper_bound_expected_usd_full_max_tokens": str(exp),
                           "historical_p0_actual_usd": hist[qid]["actual_cost_usd"]})
    total_all = sum(tot_res.values())
    man = {
        "schema": "wattbot-stage18b-planner-pilot-manifest-v1", "status": "PREPARED_NOT_DISPATCHED",
        "authorization_required": True, "model": MODEL, "cohort": "exposed Gate 3 development questions only (no zero-touch IDs read)",
        "question_ids": chosen, "categories": cat, "configs_compared": ["P1", "P2"],
        "p0_reference": "historical receipts (cannot be re-run identically; raw responses/finish_reason were not persisted)",
        "request_count": len(reqs), "pricing_per_token": {"prompt": str(pricing["prompt_per_token"]), "completion": str(pricing["completion_per_token"])},
        "conservative_reservation_total_usd": {"P1": str(tot_res["P1"]), "P2": str(tot_res["P2"]), "both": str(total_all)},
        "suggested_budget_cap_usd": str((total_all * 2).quantize(Decimal("0.001"))),
        "success_criteria_to_prespecify": [
            "fallback_used rate per config on the 3 token-exhausted + 3 sub-256 cases",
            "finish_reason and completion_tokens recorded for every request (raw_response_available=true)",
            "control questions keep >=1 valid query (single-query plans count as valid)"],
        "expected_information_gain": "separates reasoning-default token burn (P0->P1) from output-budget (P1->P2) and records finish_reason for the 7 unresolved sub-256 cases",
        "claim_policy": "no planner-reliability improvement may be claimed until this pilot is executed",
        "dispatch_command_template": "python repro/stage17/submit_pipeline.py --mode validate --qids <10 ids> --planner-config P1|P2 --budget-cap <cap> --out-dir <new dir>  # NOT RUN; requires authorization (also triggers M1 calls - use a planner-only runner; see report)",
        "requests": reqs,
    }
    (out / "STAGE18B_PLANNER_PILOT_MANIFEST.json").write_text(json.dumps(man, indent=2, default=str), encoding="utf-8")
    with (out / "STAGE18B_PLANNER_PILOT_BUDGET.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(budget[0]))
        w.writeheader(); w.writerows(budget)
    return man


def ecll_cases(out: Path):
    qs = load_gold_free_questions()
    trace = {json.loads(l)["qid"]: json.loads(l) for l in (G3 / "failure_audit/EVIDENCE_TRACE.jsonl").read_text().splitlines()}
    cached = {}
    for line in (G3 / "planner_cache_validate.jsonl").read_text().splitlines():
        r = json.loads(line); cached[r["question_id"]] = r["planner_queries"]
    dry = {}
    for line in (out / "dry_run_lineage/checkpoint_validate_dry_run.jsonl").read_text().splitlines():
        r = json.loads(line); dry[r["question_id"]] = r
    summary = []
    (out / "ecll_cases").mkdir(exist_ok=True)
    for qid in DEMO_QIDS:
        q = qs[qid]
        man = build_demand_manifest(qid=qid, question=q["question"], answer_unit=q["answer_unit"], planner_queries=cached[qid],
                                    planner_status=None, planner_provenance="stage17_gate3_planner_cache(no_status_telemetry)")
        lin = dry[qid]["lineage"]
        before = copy.deepcopy(lin)
        led = build_evidence_ledger(lineage=lin, manifest=man, lineage_provenance="stage18a_offline_dry_run_replay(not_historical)")
        assert lin == before, "ledger mutated lineage"
        hist_led = build_evidence_ledger(lineage=lineage_from_historical_trace(trace[qid]), manifest=man,
                                         lineage_provenance="stage18_0_historical_evidence_trace(partial)") if qid in trace else None
        (out / "ecll_cases" / f"{qid}_manifest.json").write_text(json.dumps(man, indent=1), encoding="utf-8")
        (out / "ecll_cases" / f"{qid}_ledger_replay.json").write_text(json.dumps(led, indent=1), encoding="utf-8")
        if hist_led:
            (out / "ecll_cases" / f"{qid}_ledger_historical_partial.json").write_text(json.dumps(hist_led, indent=1), encoding="utf-8")
        gate3_in = trace.get(qid, {}).get("request_hashes", {}).get("pre_post_retrieval_input_sha256")
        summary.append({
            "question_id": qid, "demands": len(man["demands"]),
            "unresolved_demands": [d["demand_id"] for d in man["demands"] if d["resolution"] == "unresolved"],
            "entries": led["metrics"]["entry_count"], "metrics_replay": led["metrics"],
            "metrics_historical_partial": hist_led["metrics"] if hist_led else None,
            "missing_historical": hist_led["missing_artifacts"] if hist_led else "no historical trace row",
            "replay_input_sha256": dry[qid]["receipt"]["input_sha256"],
            "historical_pre_visual_input_sha256": gate3_in,
            "pre_visual_input_sha256_match": (dry[qid]["receipt"]["input_sha256"] == gate3_in) if gate3_in else None,
            "planner_queries": cached[qid],
        })
    (out / "ecll_cases/CASE_SUMMARY.json").write_text(json.dumps(summary, indent=1), encoding="utf-8")
    return summary


def main(out: Path):
    out.mkdir(parents=True, exist_ok=True)
    rows = historical_receipts()
    with (out / "STAGE18B_PLANNER_RECEIPTS.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    from collections import Counter
    print(Counter(r["classification"] for r in rows), sum(r["literal_question_fallback"] for r in rows), sum(r["hit_256_cap"] for r in rows))
    man = pilot(rows, out)
    print(man["question_ids"], man["conservative_reservation_total_usd"], man["suggested_budget_cap_usd"])
    for s in ecll_cases(out):
        print(s["question_id"], s["demands"], s["entries"], s["pre_visual_input_sha256_match"], {k: v for k, v in s["metrics_replay"].items() if k not in ("lineage_stages_observed", "evidence_demand_coverage_note")})


if __name__ == "__main__":
    main(Path(sys.argv[1]))
