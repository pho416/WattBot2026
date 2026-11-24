"""Phase 4: question x candidate matrix and per-candidate summaries.

Level 1 (HISTORICAL MEASURED) comes only from the official per-question registry.
Level 2 (OFFLINE REQUEST/EVIDENCE VERIFIED) comes only from the evidence probe.
The two levels are kept in separately prefixed columns and never aggregated together.
"""
from __future__ import annotations

import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "outputs/research/failure_candidate_comparison"
CANDIDATES = ("A", "B", "BD", "BF", "BD_C2", "BD_C2_V")


def main() -> int:
    target = OUT / "QUESTION_CANDIDATE_MATRIX.csv"
    if target.exists():
        raise SystemExit("Matrix exists; never overwrite")
    registry = list(csv.DictReader((OUT / "HISTORICAL_FAILURE_REGISTRY.csv").open(encoding="utf-8")))
    evidence = list(csv.DictReader((OUT / "EVIDENCE_COVERAGE_COMPARISON.csv").open(encoding="utf-8")))
    builds = {json.loads(l)["question_id"] + "|" + json.loads(l)["candidate"]: json.loads(l)
              for l in (OUT / "requests/CANDIDATE_REQUESTS.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()}
    qids = sorted({r["question_id"] for r in registry if r["classification"] != "NOT_EVALUATED"} | {"q496"})
    l1 = {}
    for r in registry:
        if r["classification"] == "NOT_EVALUATED":
            continue
        tag = {"PASS": "CORRECT", "FAIL_FALSE_ABSTENTION": "ABSTAIN", "FAIL_INCORRECT_NONBLANK": "WRONG"}[r["classification"]]
        l1.setdefault(r["question_id"], {})[f"L1_{r['experiment']}__{r['arm']}"] = f"{tag}|citF1={r['citation_f1']}"
    hist_ev = {}
    cur_ev = {}
    for e in evidence:
        if e["level"] == "HISTORICAL_PHYSICAL_REQUEST":
            hist_ev.setdefault(e["question_id"], {})[f"L2hist_{e['experiment']}__{e['candidate']}"] = \
                f"{e['evidence_status']}|cov={e['quote_coverage']}|docs={e['gold_documents_in_request']}"
        else:
            cur_ev.setdefault(e["question_id"], {})[e["candidate"]] = e
    rows = []
    for q in qids:
        row = {"question_id": q, **l1.get(q, {}), **hist_ev.get(q, {})}
        for c in CANDIDATES:
            e = cur_ev.get(q, {}).get(c)
            b = builds.get(f"{q}|{c}", {})
            if e is None:
                row[f"L2_{c}"] = "NOT_RUN" if not b else b.get("status")
                continue
            status = e["evidence_status"]
            if c == "BD_C2_V":
                if b.get("figure_inserted"):
                    status += "+FIGURE_EVIDENCE_VERIFIED"
                elif b.get("figure_reason") == "AMBIGUOUS_FIGURE_SCOPE":
                    status += "+AMBIGUOUS_EVIDENCE(figure)"
            if c == "BD_C2" and b.get("c2_spans"):
                status += f"+C2_SPANS={len(b['c2_spans'])}"
            row[f"L2_{c}"] = f"{status}|cov={e['quote_coverage']}|docs={e['gold_documents_in_request']}|bytes={e['wire_bytes']}"
        row["query_source"] = next((b.get("query_source") for k, b in builds.items() if k.startswith(q + "|")), "NOT_RUN")
        rows.append(row)
    fields = ["question_id", "query_source"]
    for r in rows:
        fields += [k for k in r if k not in fields]
    with target.open("w", encoding="utf-8", newline="") as handle:
        w = csv.DictWriter(handle, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)

    # Level 2 per-candidate summary (offline evidence only; no accuracy).
    summary = {}
    for c in CANDIDATES:
        es = [e for q in qids for e in [cur_ev.get(q, {}).get(c)] if e and e.get("wire_bytes")]
        bs = [builds[f"{q}|{c}"] for q in qids if f"{q}|{c}" in builds]
        summary[c] = {
            "questions_built": sum(b["status"] == "BUILT" for b in bs),
            "request_build_failures": sum(b["status"] != "BUILT" for b in bs),
            "answer_evidence_in_final_request": sum(e["evidence_status"] == "ANSWER_EVIDENCE_IN_FINAL_REQUEST" for e in es),
            "partial_answer_evidence": sum(e["evidence_status"] == "PARTIAL_ANSWER_EVIDENCE" for e in es),
            "document_only": sum(e["evidence_status"] == "DOCUMENT_RETRIEVED" for e in es),
            "insufficient_evidence": sum(e["evidence_status"] == "INSUFFICIENT_EVIDENCE" for e in es),
            "gold_document_missing": sum(e["gold_documents_in_request"] == "NONE" for e in es),
            "c2_spans_added": sum(bool(b.get("c2_spans")) for b in bs),
            "figure_evidence_inserted": sum(bool(b.get("figure_inserted")) for b in bs),
            "figure_ambiguous": sum(b.get("figure_reason") == "AMBIGUOUS_FIGURE_SCOPE" for b in bs),
            "max_wire_bytes": max((int(e["wire_bytes"]) for e in es), default=None),
            "mean_wire_bytes": round(sum(int(e["wire_bytes"]) for e in es) / len(es)) if es else None,
            "archived_hash_matches": sum(b.get("matches_archived_physical_request") is True for b in bs),
            "archived_hash_mismatches": sum(b.get("matches_archived_physical_request") is False for b in bs),
            "mock_planner_questions": sum(b.get("query_source") == "MOCK_ORIGINAL_QUESTION" for b in bs),
        }
    (OUT / "LEVEL2_CANDIDATE_SUMMARY.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
