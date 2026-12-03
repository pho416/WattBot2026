"""Prepare two new q009 P3 diagnostic requests with max_tokens=16384 (preserving prompts verbatim).

Zero paid calls. Preserves P3 pilot results, Exact Adaptive E5, and all prior commitments.
"""
from __future__ import annotations

import copy
import gzip
import hashlib
import json
import sys
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from repro.m1_scn.prepare_phase_b2 import IN_RATE, MAX_TOKENS_B2, MODEL_ID, OUT_RATE, RES_B2  # noqa: E402
from wattbot.common import digest  # noqa: E402

P = ROOT / "outputs/research/cp_full60_stability_prep_20261128"
PILOT_ARC = P / "P3_EXPANDED_PILOT_12_REQUESTS.jsonl.gz"
PILOT_EVAL = P / "P3_PILOT_12_EVALUATION_RESULTS.json"
OUT_ARC = P / "P3_Q009_16K_REQUESTS.jsonl.gz"
OUT_MAN = P / "P3_Q009_16K_MANIFEST.json"


def main() -> None:
    pilot_eval = json.loads(PILOT_EVAL.read_text(encoding="utf-8"))
    prior_committed = Decimal(pilot_eval["total_committed_usd"])
    assert prior_committed == Decimal("0.107383040")

    pb_resps = [json.loads(l) for l in (P / "PHASE_B_RESPONSES.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    pb_man = {r["question_id"]: r for r in json.loads((P / "PHASE_B_STRUCTURED_M1_MANIFEST.json").read_text(encoding="utf-8"))["requests"]}
    mean_pt_per_wire = sum(
        Decimal(int(r["usage"]["prompt_tokens"])) / Decimal(pb_man[r["question_id"]]["wire_bytes"])
        for r in pb_resps
    ) / Decimal(len(pb_resps))
    # Expected completion tokens for q009 P3 (truncated at 4096 -> estimate 6500 with 16384 headroom)
    est_ct = Decimal("6500")

    q009_base = [
        json.loads(l) for l in gzip.open(PILOT_ARC, "rt", encoding="utf-8")
        if json.loads(l)["question_id"] == "q009"
    ]
    assert [(r["question_id"], r["ordering"]) for r in q009_base] == [("q009", "forward"), ("q009", "reverse")]

    req_rows = []
    with gzip.open(OUT_ARC, "wt", encoding="utf-8") as gz:
        for base in q009_base:
            req = copy.deepcopy(base["request"])
            assert req["model"] == MODEL_ID
            assert req["max_tokens"] == 4096
            req["max_tokens"] = MAX_TOKENS_B2  # 16384; prompts & all other settings preserved verbatim

            wire = json.dumps(req, ensure_ascii=False).encode("utf-8")
            assert len(wire) <= 256000
            canon_sha = digest(req)
            wire_sha = hashlib.sha256(wire).hexdigest()

            est_pt = (Decimal(len(wire)) * mean_pt_per_wire).quantize(Decimal("0.01"))
            est_cost = (est_pt * IN_RATE + est_ct * OUT_RATE).quantize(Decimal("0.000000001"))
            est_plus10 = (est_cost * Decimal("1.10")).quantize(Decimal("0.000000001"))

            gz.write(json.dumps({
                "question_id": "q009",
                "ordering": base["ordering"],
                "base_p3_canonical_sha256": base["canonical_sha256"],
                "canonical_sha256": canon_sha,
                "wire_sha256": wire_sha,
                "wire_bytes": len(wire),
                "option_ids": base["option_ids"],
                "request": req,
            }, ensure_ascii=False) + "\n")

            req_rows.append({
                "question_id": "q009",
                "ordering": base["ordering"],
                "base_p3_canonical_sha256": base["canonical_sha256"],
                "canonical_sha256": canon_sha,
                "wire_sha256": wire_sha,
                "wire_bytes": len(wire),
                "max_tokens": MAX_TOKENS_B2,
                "estimated_cost_usd": str(est_cost),
                "estimated_cost_plus_10pct_usd": str(est_plus10),
                "conservative_reservation_usd": str(RES_B2),
            })

    arc_sha = hashlib.sha256(OUT_ARC.read_bytes()).hexdigest()
    exp_sum = sum(Decimal(r["estimated_cost_usd"]) for r in req_rows)
    plus10_sum = sum(Decimal(r["estimated_cost_plus_10pct_usd"]) for r in req_rows)
    seq_peak = (prior_committed + Decimal(req_rows[0]["estimated_cost_plus_10pct_usd"]) + RES_B2).quantize(Decimal("0.000000001"))

    man = {
        "schema": "wattbot-p3-q009-16k-manifest-v1",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "status": "PREPARED_NOT_AUTHORIZED",
        "paid_calls": 0,
        "study_classification": "manual_mechanism_diagnostic_not_deployable_logic",
        "prompts_and_settings_preserved_except_max_tokens": True,
        "request_archive_path": str(OUT_ARC.relative_to(ROOT)),
        "request_archive_sha256": arc_sha,
        "requests": req_rows,
        "budget_usd": {
            "prior_committed_incl_q057_usd": str(prior_committed),
            "expected_2_requests_usd": str(exp_sum),
            "expected_2_requests_plus_10pct_usd": str(plus10_sum),
            "per_request_conservative_reservation_usd": str(RES_B2),
            "conservative_sequential_peak_incl_prior_usd": str(seq_peak),
        },
    }
    OUT_MAN.write_text(json.dumps(man, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "status": man["status"],
        "archive_sha256": arc_sha,
        "budget_usd": man["budget_usd"],
        "requests": [{k: r[k] for k in ("ordering", "wire_bytes", "canonical_sha256", "estimated_cost_plus_10pct_usd")} for r in req_rows],
    }, indent=2))


if __name__ == "__main__":
    main()
