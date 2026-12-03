"""Targeted Tolerance-Aware E5 (tol=0.002) confirmation for candidate_v2 on Flash.

Completes:
1. q009: loads 3 saved M1-Scope v2 samples -> runs up to 2 fresh Flash calls (#4-#5).
2. q176: loads 1 saved M1-Scope v2 sample  -> runs up to 4 fresh Flash calls (#2-#5).
Also evaluates the fixed host-side Layer 2 trigger on the winning response of each question.

Defaults to offline dry-run. Pass --live to dispatch paid calls.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from decimal import Decimal
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from experiments.model_probe_v1.consensus_policy import (
    DEFAULT_NUMERIC_TOL,
    extract_grounded_citations,
    select_e5_vote,
    should_run_layer2_citation_lock,
)
from experiments.model_probe_v1.harness import (
    GOLD,
    _save,
    evaluate,
    live_transport,
    load_frozen,
    make_request,
    verify_endpoint,
)
from repro.stage17.submit_pipeline import load_metadata_index

MODEL = "deepseek/deepseek-v4.1-flash-1017"
ROUTE = "wafer/us"
IN_PRICE = Decimal("0.036")
OUT_PRICE = Decimal("0.50")
CONTEXT_LIMIT = 1048576
RESERVATION = Decimal("0.041844736")
DEFAULT_PRIOR = Decimal("0.641726817")
DEFAULT_CAP = Decimal("0.750")

SCREEN_A_JSON = ROOT / "outputs/research/screen_a_m1_scope_v2_20261201/SCREEN_A_10Q_RESULTS.json"
STABILITY_7CALL_JSON = ROOT / "outputs/research/screen_a_v2_stability_7call_20261201/V2_STABILITY_7CALL_RESULTS.json"
DEFAULT_OUT_DIR = ROOT / "outputs/research/candidate_v2_e5_confirm_20261201"


def _extract_saved_entry(row: dict[str, Any], source_label: str) -> dict[str, Any]:
    """Normalize saved M1-Scope v2 sample row into a uniform dict for select_e5_vote."""
    block = row.get("scope_v2") if isinstance(row.get("scope_v2"), dict) else row
    parsed = block.get("parsed") if isinstance(block.get("parsed"), dict) else {}
    grounding = block.get("grounding") if isinstance(block.get("grounding"), dict) else {}
    answer_value = block.get("answer_value", parsed.get("answer_value"))
    if answer_value is None:
        raise ValueError(f"Missing answer_value in saved row from {source_label}")
    return {
        "source": source_label,
        "answer_value": answer_value,
        "citations": block.get("citations", parsed.get("ref_id")),
        "grounding": grounding,
        "official_score": block.get("official_score"),
        "parsed": parsed,
    }


def load_saved_v2_seeds() -> dict[str, list[dict[str, Any]]]:
    """Load the 3 saved q009 samples and 1 saved q176 sample from prior M1-Scope v2 runs."""
    seeds: dict[str, list[dict[str, Any]]] = {"q009": [], "q176": []}

    screen_a = json.loads(SCREEN_A_JSON.read_text())
    for row in screen_a.get("rows", screen_a if isinstance(screen_a, list) else []):
        if row.get("question_id") == "q009":
            seeds["q009"].append(_extract_saved_entry(row, "screen_a_sample_1"))

    stab = json.loads(STABILITY_7CALL_JSON.read_text())
    for row in stab.get("rows", []):
        qid = row.get("question_id")
        if qid == "q009":
            seeds["q009"].append(_extract_saved_entry(row, f"stability_sample_{row.get('sample_idx')}"))
        elif qid == "q176":
            seeds["q176"].append(_extract_saved_entry(row, f"stability_sample_{row.get('sample_idx')}"))

    if len(seeds["q009"]) != 3 or len(seeds["q176"]) != 1:
        raise ValueError(f"Unexpected seed counts: q009={len(seeds['q009'])}, q176={len(seeds['q176'])}")
    return seeds


def run_confirmation(*, live: bool, prior: Decimal, cap: Decimal, out_dir: Path) -> dict[str, Any]:
    qids = ["q009", "q176"]
    frozen = load_frozen(qids)
    seeds = load_saved_v2_seeds()

    if not live:
        return {
            "status": "OFFLINE_DRYRUN_OK",
            "model": MODEL,
            "route": ROUTE,
            "tol": DEFAULT_NUMERIC_TOL,
            "prior": str(prior),
            "cap": str(cap),
            "reservation": str(RESERVATION),
            "seeds": {q: [s["answer_value"] for s in lst] for q, lst in seeds.items()},
            "q009_initial_vote": select_e5_vote(seeds["q009"], tol=DEFAULT_NUMERIC_TOL),
            "q176_initial_vote": select_e5_vote(seeds["q176"], tol=DEFAULT_NUMERIC_TOL),
        }

    ledger_path = out_dir / "EXECUTION_LEDGER.json"
    if ledger_path.exists():
        raise ValueError(f"Ledger already exists (no auto-resume): {ledger_path}")
    out_dir.mkdir(parents=True, exist_ok=True)

    golds = json.loads(GOLD.read_text())
    metadata = load_metadata_index()
    state: dict[str, Any] = {
        "prior": str(prior),
        "cap": str(cap),
        "reservation": str(RESERVATION),
        "tol": DEFAULT_NUMERIC_TOL,
        "model": MODEL,
        "route": ROUTE,
        "entries": [],
        "questions": {},
        "status": "running",
    }
    _save(ledger_path, state)

    for qid in qids:
        pool = list(seeds[qid])
        vote = select_e5_vote(pool, tol=DEFAULT_NUMERIC_TOL, quorum=3, max_samples=5)

        while vote["decision"] == "CONTINUE":
            sample_num = len(pool) + 1
            spent = prior + sum((Decimal(e["actual_cost"]) for e in state["entries"] if e["status"] == "settled"), Decimal(0))
            if spent + RESERVATION > cap:
                state.update(status="budget_interruption", reason=f"reservation exceeds cap before {qid}#{sample_num}")
                _save(ledger_path, state)
                return state

            verified = verify_endpoint(MODEL, ROUTE, IN_PRICE, OUT_PRICE, CONTEXT_LIMIT)
            body = make_request(frozen[qid], MODEL, "m1_scope_v2", ROUTE, IN_PRICE, OUT_PRICE)
            wire = json.dumps(body, ensure_ascii=False).encode()
            entry: dict[str, Any] = {
                "question_id": qid,
                "sample_idx": sample_num,
                "status": "reserved",
                "committed_before": str(spent),
                "reservation": str(RESERVATION),
                "wire_sha256": hashlib.sha256(wire).hexdigest(),
            }
            state["entries"].append(entry)
            _save(ledger_path, state)

            try:
                response = live_transport(body)
                entry["usage"] = response.get("usage")
                cost = Decimal(str(response["usage"]["cost"]))
                if (
                    not cost.is_finite()
                    or cost < 0
                    or cost > RESERVATION
                    or response.get("model") != MODEL
                    or response.get("provider") != verified.get("provider_name")
                    or len(response.get("choices", [])) != 1
                ):
                    raise ValueError("invalid cost or response identity")

                entry.update(status="settled", actual_cost=str(cost), committed_after=str(spent + cost))
                choice = response["choices"][0]
                entry["finish_reason"] = choice.get("finish_reason")
                entry["raw_output"] = choice.get("message", {}).get("content", "")
                if entry["finish_reason"] != "stop":
                    raise ValueError(f"non-stop finish: {entry['finish_reason']}")

                ev = evaluate(frozen[qid], entry["raw_output"], golds[qid], metadata)
                entry["evaluation"] = ev
                _save(ledger_path, state)

                pool.append({
                    "source": f"live_sample_{sample_num}",
                    "answer_value": ev["grounded"]["answer_value"],
                    "citations": ev["grounded"]["ref_id"],
                    "grounding": ev["grounding"],
                    "official_score": ev["official_score"],
                    "parsed": ev["grounded"],
                })
                vote = select_e5_vote(pool, tol=DEFAULT_NUMERIC_TOL, quorum=3, max_samples=5)
            except Exception as ex:
                if entry["status"] == "reserved":
                    entry["status"] = "uncertain"
                state.update(status="failure", reason=f"{type(ex).__name__}: {ex}")
                _save(ledger_path, state)
                return state

        winner = pool[vote["selected_index"]]
        state["questions"][qid] = {
            "decision": vote["decision"],
            "stopped_at": vote["stopped_at"],
            "selected_index": vote["selected_index"],
            "all_values": [p["answer_value"] for p in pool],
            "winner_answer_value": winner["answer_value"],
            "winner_citations": extract_grounded_citations(winner),
            "winner_official_score": winner["official_score"],
            "layer2_trigger": should_run_layer2_citation_lock(winner),
        }
        _save(ledger_path, state)

    total_spent = sum((Decimal(e["actual_cost"]) for e in state["entries"] if e["status"] == "settled"), Decimal(0))
    state.update(
        status="completed",
        incremental_usd=str(total_spent),
        cumulative_usd=str(prior + total_spent),
    )
    _save(ledger_path, state)
    return state


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--live", action="store_true")
    p.add_argument("--prior", type=Decimal, default=DEFAULT_PRIOR)
    p.add_argument("--cap", type=Decimal, default=DEFAULT_CAP)
    p.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    args = p.parse_args()
    result = run_confirmation(live=args.live, prior=args.prior, cap=args.cap, out_dir=args.out_dir)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()