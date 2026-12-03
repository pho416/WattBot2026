"""Offline reconciliation and evaluation of interrupted Phase B & ensemble sensitivity (0 paid calls)."""
from __future__ import annotations

import gzip
import hashlib
import json
import re
import sys
import unicodedata
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from wattbot.common import digest  # noqa: E402

P = ROOT / "outputs/research/cp_full60_stability_prep_20261128"
HIST = ROOT / "outputs/research/post_oracle_cp_60q_prep_20261127/CP_60Q_WAFER_EXECUTION_LEDGER.json"
GOLD = ROOT / "outputs/research/cp_offline_review_20261128/gold_exposed_60.json"
IN_RATE = Decimal("0.000000036")
OUT_RATE = Decimal("0.0000005")
CAP_USD = Decimal("0.07")
FROZEN_RES = Decimal("0.041844736")


def _norm_strict(s: str | None) -> str:
    return re.sub(r"\s+", " ", (s or "").strip()).lower()


def _norm_pdf(s: str | None) -> str:
    t = unicodedata.normalize("NFKC", s or "")
    t = t.replace("\u00ad", "").replace("×", "x").replace("−", "-").replace("–", "-")
    t = re.sub(r"-\s*\n\s*", "", t)
    t = re.sub(r"(\d+\.\d+)\s+(\d+)", r"\1\2", t)
    t = re.sub(r",(\d+)\s", ", ", t)
    t = t.replace("≈", " approximately ")
    return re.sub(r"\s+", " ", t).strip().lower()


def _split_ref_blocks(msg: str) -> dict[str, str]:
    by_doc: dict[str, str] = {}
    matches = list(re.finditer(r"\[ref_id=([A-Za-z0-9_.-]+)\]", msg))
    for i, m in enumerate(matches):
        doc = m.group(1)
        end = matches[i + 1].start() if i + 1 < len(matches) else len(msg)
        by_doc.setdefault(doc, "")
        by_doc[doc] += " " + msg[m.end() : end]
    return by_doc


def _extract_candidates(raw: str) -> tuple[bool, dict[str, Any]]:
    try:
        return True, json.loads(raw)
    except Exception:
        pass
    cands: list[dict[str, Any]] = []
    m = re.search(r'"candidates"\s*:\s*\[', raw)
    if not m:
        return False, {"candidates": [], "non_numeric_observations": [], "ambiguities": []}
    depth = 0
    in_str = False
    esc = False
    obj_start = None
    for pos in range(m.end(), len(raw)):
        ch = raw[pos]
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
            continue
        if ch == '"':
            in_str = True
        elif ch == "{":
            if depth == 0:
                obj_start = pos
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0 and obj_start is not None:
                try:
                    cands.append(json.loads(raw[obj_start : pos + 1]))
                except Exception:
                    pass
                obj_start = None
        elif ch == "]" and depth == 0:
            break
    return False, {"candidates": cands, "non_numeric_observations": [], "ambiguities": []}


def main() -> None:
    freeze = json.loads((P / "FREEZE_SHA256.json").read_text(encoding="utf-8"))
    freeze_ok = {k: hashlib.sha256((P / k).read_bytes()).hexdigest() == v for k, v in freeze.items()}
    assert all(freeze_ok.values()), f"Frozen artifact mismatch: {freeze_ok}"

    mbytes = (P / "PHASE_B_STRUCTURED_M1_MANIFEST.json").read_bytes()
    manifest = json.loads(mbytes)
    arc = P / "PHASE_B_STRUCTURED_M1_REQUESTS.jsonl.gz"
    reqs = {r["question_id"]: r for r in (json.loads(l) for l in gzip.open(arc, "rt", encoding="utf-8"))}
    hb = HIST.read_bytes()
    hist = json.loads(hb)
    unres = [e for e in hist["entries"] if e["status"] not in ("completed", "cancelled")]
    assert len(unres) == 1 and unres[0]["rows"][0][0] == "q057"
    liability = Decimal(unres[0]["reserved_usd"])

    ledger = json.loads((P / "PHASE_B_EXECUTION_LEDGER.json").read_text(encoding="utf-8"))
    resps = [json.loads(l) for l in (P / "PHASE_B_RESPONSES.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    assert len(ledger["entries"]) == len(resps) == 5

    assert hashlib.sha256(arc.read_bytes()).hexdigest() == manifest["request_archive_sha256"]
    assert hashlib.sha256(mbytes).hexdigest() == ledger["manifest_sha256"]
    assert hashlib.sha256(hb).hexdigest() == ledger["historical_ledger_sha256"]

    settled_sum = Decimal(0)
    per_entry_recon = []
    for e, r in zip(ledger["entries"], resps):
        q = e["question_id"]
        rq = reqs[q]
        wb = json.dumps(rq["request"], ensure_ascii=False).encode()
        assert q == r["question_id"]
        assert e["request_sha256"] == r["request_sha256"] == rq["canonical_sha256"] == digest(rq["request"])
        assert e["wire_sha256"] == r["wire_sha256"] == rq["wire_sha256"] == hashlib.sha256(wb).hexdigest()
        assert e["response_id"] == r["response_id"]
        assert e["actual_cost_usd"] == r["actual_cost_usd"]
        assert e["status"] == "completed"
        assert r["provider"] == "Wafer" and r["model"] == "deepseek/deepseek-v4.1-flash-1017"
        u = r["usage"]
        calc_cost = Decimal(str(u["cost"])) if u.get("cost") is not None else (
            Decimal(int(u["prompt_tokens"])) * IN_RATE + Decimal(int(u["completion_tokens"])) * OUT_RATE
        )
        assert Decimal(r["actual_cost_usd"]) == calc_cost
        settled_sum += Decimal(r["actual_cost_usd"])
        per_entry_recon.append({
            "question_id": q,
            "finish_reason": r["finish_reason"],
            "prompt_tokens": int(u["prompt_tokens"]),
            "completion_tokens": int(u["completion_tokens"]),
            "reasoning_tokens": int((u.get("completion_tokens_details") or {}).get("reasoning_tokens") or 0),
            "actual_cost_usd": r["actual_cost_usd"],
            "response_id": r["response_id"],
            "wire_bytes": len(wb),
        })

    committed = liability + settled_sum
    remaining = CAP_USD - committed
    assert str(committed) == ledger["committed_usd"]
    assert committed + FROZEN_RES > CAP_USD

    pa = json.load((P / "PHASE_A_CANDIDATES_FROZEN.json").open(encoding="utf-8"))
    pa_diag = json.load((P / "PHASE_A_DIAGNOSTIC_EVALUATION.json").open(encoding="utf-8"))
    gold = json.load(GOLD.open(encoding="utf-8"))

    # Per-case Phase B grounding, ambiguity, literal vs complete calculation audit
    resp_by_q = {r["question_id"]: r for r in resps}
    case_evals = []
    tot_c = tot_vis = tot_strict = tot_norm = 0
    for q in manifest["questions"]:
        g = gold[q]
        pa_case = pa["cases"][q]
        pa_flat_n = sum(len(grp.get("candidates", [])) for grp in pa_case["groups"]["groups"])
        msg = reqs[q]["request"]["messages"][1]["content"]
        by_doc = _split_ref_blocks(msg)
        vis_refs = sorted(by_doc.keys())
        g_refs = re.findall(r"[A-Za-z0-9_.-]+", g["ref_id"])
        missing_g_refs = [x for x in g_refs if x not in vis_refs]

        if q not in resp_by_q:
            case_evals.append({
                "question_id": q,
                "phase_b_status": "not_dispatched_stopped_cap",
                "phase_a_literal_candidates": pa_flat_n,
                "missing_gold_refs_in_cp": missing_g_refs,
                "literal_vs_calculation": "Phase A literal-only (0 calculations); Phase B not dispatched under $0.07 cap + $0.041844736 reservation.",
            })
            continue

        r = resp_by_q[q]
        strict_json, parsed = _extract_candidates(r["raw_content"])
        cands = parsed.get("candidates") or []
        non_num = parsed.get("non_numeric_observations") or []
        ambig = parsed.get("ambiguities") or []
        vis_ok = 0
        strict_ok = 0
        norm_ok = 0
        for c in cands:
            sid = c.get("source_id")
            exc = c.get("supporting_excerpt") or ""
            in_v = sid in by_doc
            vis_ok += int(in_v)
            if in_v:
                if _norm_strict(exc) in _norm_strict(by_doc[sid]):
                    strict_ok += 1
                    norm_ok += 1
                else:
                    doc_n = _norm_pdf(by_doc[sid])
                    parts = [_norm_pdf(p) for p in re.split(r"\s*\.\.\.\s*|\s*…\s*", exc) if p.strip()]
                    if parts and all(p in doc_n for p in parts):
                        norm_ok += 1
        tot_c += len(cands)
        tot_vis += vis_ok
        tot_strict += strict_ok
        tot_norm += norm_ok
        case_evals.append({
            "question_id": q,
            "phase_b_status": "completed_truncated" if r["finish_reason"] == "length" else "completed_stop",
            "finish_reason": r["finish_reason"],
            "strict_json_valid": strict_json,
            "phase_a_literal_candidates": pa_flat_n,
            "phase_b_salvaged_candidates": len(cands),
            "non_numeric_observations": len(non_num),
            "ambiguities": len(ambig),
            "source_id_visible": f"{vis_ok}/{len(cands)}",
            "verbatim_excerpt_match": f"{strict_ok}/{len(cands)}",
            "pdf_norm_excerpt_match": f"{norm_ok}/{len(cands)}",
            "missing_gold_refs_in_cp": missing_g_refs,
        })

    ens = json.load((P / "ENSEMBLE_RESPONSE_ID_SENSITIVITY.json").open(encoding="utf-8"))
    st = json.load((P / "STABILITY_59_F1_RESULTS.json").open(encoding="utf-8"))

    out = {
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "paid_calls_by_resume_check": 0,
        "process_running": False,
        "ledger_status": ledger["status"],
        "next_qid": ledger["next_qid"],
        "freeze_hashes_verified": freeze_ok,
        "budget_reconciliation": {
            "cap_usd": str(CAP_USD),
            "frozen_per_request_reservation_usd": str(FROZEN_RES),
            "q057_unresolved_liability_usd": str(liability),
            "phase_b_settled_spend_usd": str(settled_sum),
            "total_committed_usd": str(committed),
            "remaining_under_cap_usd": str(remaining),
            "next_request_committed_plus_frozen_res_usd": str(committed + FROZEN_RES),
            "remaining_authorized_requests_under_frozen_policy": 0,
        },
        "reconciled_completed_requests": per_entry_recon,
        "phase_a_summary": {
            "cases": len(pa["cases"]),
            "total_literal_candidates": sum(
                sum(len(g.get("candidates", [])) for g in v["groups"]["groups"]) for v in pa["cases"].values()
            ),
            "annotated_occurrence_recall": f"{pa_diag['found']}/{pa_diag['diagnostic_occurrences']}",
            "complete_candidate_calculations": 0,
        },
        "phase_b_aggregate_grounding": {
            "dispatched": 5,
            "strict_json_stop": 3,
            "length_truncated_8192": 2,
            "total_candidates": tot_c,
            "source_id_visible": f"{tot_vis}/{tot_c}",
            "verbatim_excerpt_match": f"{tot_strict}/{tot_c}",
            "pdf_norm_excerpt_match": f"{tot_norm}/{tot_c}",
        },
        "case_evaluations": case_evals,
        "ensemble_sensitivity": {k: v for k, v in ens.items() if k != "rows"},
        "stability_summary": st["summary"],
        "gpu_visual_status": "HOLD (insufficient free VRAM; unchanged single-device Qwen pipeline not runnable)",
    }
    (P / "PHASE_B_RECONCILIATION_AND_EVALUATION.json").write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "ledger_status": out["ledger_status"],
        "budget_reconciliation": out["budget_reconciliation"],
        "phase_b_aggregate_grounding": out["phase_b_aggregate_grounding"],
    }, indent=2))


if __name__ == "__main__":
    main()
