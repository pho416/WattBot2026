"""Stage 10B.2 follow-up: source-grounded figure selection for the frozen q565 request.

Writes only to outputs/research/stage10b2_geometry_repairs/figure_selection_followup/.
No provider calls, no labels, no scorer, no numeric-proximity selection.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re
import sys

import fitz

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "repro/stage10b1"))
import integrate_q565 as integ  # noqa: E402
from wattbot.visual import figure_evidence as fe  # noqa: E402
from wattbot.evidence import c2_requests as c2  # noqa: E402

PREV = ROOT / "outputs/research/stage10b2_geometry_repairs"
OUT = PREV / "figure_selection_followup"


def figure_sentences(pdf: Path, label: str) -> list[str]:
    """Source sentences that cite a figure label (diagnostic context only)."""
    num = re.search(r"\d+", label).group(0)
    with fitz.open(pdf) as doc:
        text = " ".join(" ".join(p.get_text().split()) for p in doc)
    sentences = re.split(r"(?<=[.!?])\s+(?=[A-Z(])", text)
    return [s[:400] for s in sentences if re.search(rf"\bFig(?:ure)?\.?\s*{num}\b", s)][:6]


def main() -> int:
    if OUT.exists():
        raise SystemExit("Follow-up outputs already exist; never overwrite")
    OUT.mkdir(parents=True)
    body = integ.frozen_requests()[integ.QID]
    replay = json.loads((ROOT / "outputs/research/stage11a_bd_c2_native/frozen_replay/FROZEN_REPLAY_RECEIPT.json")
                        .read_text(encoding="utf-8"))
    expected = next(r for r in replay["records"] if r["question_id"] == integ.QID)["recovered"]
    frozen_ok = c2.request_identity(body)["stage10a_request_sha256"] == expected["stage10a_request_sha256"]
    prompt = body["messages"][1]["content"]
    question = c2.question_from_prompt(prompt)
    unit = c2.UNIT_RE.search(prompt).group(1)
    live = json.loads((integ.CAMPAIGN / "PROMPT_AND_EVIDENCE_LIVE.jsonl").read_text(encoding="utf-8-sig"))["records"]
    node_ids = next(r for r in live if r["question_id"] == integ.QID and r["arm"] == "BD")["node_ids"]
    parsed, sources = c2.load_authenticated_corpus(ROOT)
    records, collection = fe.collect_records(prompt, node_ids, root=ROOT, sources=sources)
    record, audit = fe.select_record(question, unit, records)
    again, audit_again = fe.select_record(question, unit, records)
    before = json.loads((PREV / "INTEGRATION_RECEIPT.json").read_text(encoding="utf-8"))["selection"]["ranking"]
    pdf = ROOT / "data/papers/xia2024.pdf"
    context = {r.figure_label: {"caption": r.caption, "y_axis_title": r.y_axis_title,
                                "components": sorted({p[0] for row in r.rows for p in row[4] if p[0]}),
                                "categories": [row[0] for row in r.rows],
                                "source_sentences": figure_sentences(pdf, r.figure_label)}
               for r in records if r.document_id == "xia2024" and r.panel_title == "Mixtral"}
    result = {"schema": "wattbot-stage10b2-figure-selection-v1", "question_id": integ.QID,
              "question_source": "frozen cohort manifest text as embedded in the frozen BD+C2 prompt",
              "question": question, "answer_unit": unit,
              "frozen_bd_c2_matches_stage11a_replay": frozen_ok,
              "before_selector": {"rule": "token-overlap count; ties abstain", "ranking": before,
                                  "decision": "ABSTAIN (tie)"},
              "after_selector": audit, "deterministic_repeat": (again is record) and audit_again == audit,
              "candidate_source_context": context, "collection": collection,
              "provider_calls": 0, "labels_read": 0, "scorer_read": False}
    if record is None:
        result["integration"] = {"status": "ABSTAINED", "reason": audit["reason"],
                                 "bd_c2_request_unchanged": True,
                                 "bd_c2_request_sha256": hashlib.sha256(c2.wire_bytes(body)).hexdigest(),
                                 "figure_evidence_in_final_request": False}
        status = "FIGURE_SELECTION_AMBIGUOUS" if audit["reason"] == fe.AMBIGUOUS else "FIGURE_SELECTION_PARTIAL"
    else:
        integ.OUT = OUT
        exit_code = integ.main()
        receipt = json.loads((OUT / "INTEGRATION_RECEIPT.json").read_text(encoding="utf-8"))
        result["integration"] = {"status": receipt["status"], "checks": receipt["checks"], "exit": exit_code}
        status = "FIGURE_SELECTION_REPAIR_PASS" if receipt["status"] == "PASS" else "FIGURE_SELECTION_PARTIAL"
    result["status"] = status
    (OUT / "SELECTION_RECEIPT.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n",
                                                encoding="utf-8")
    print(json.dumps({k: result[k] for k in ("status", "question", "answer_unit", "after_selector", "integration",
                                             "deterministic_repeat")}, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
