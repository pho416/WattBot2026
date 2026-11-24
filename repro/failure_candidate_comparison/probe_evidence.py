"""Phase 3 evidence probe (post-build; the only step that reads development reference fields).

For every registry failure question it probes (a) the exact archived physical requests of
post-8D historical arms (digest-verified against the run ledger) and (b) the offline-built
current candidate requests. Reference fields come from data/raw/train_QA.csv, the
development label file used by the official scorer after each prediction freeze.
Protected test labels are not accessed. Nothing here builds or sends requests.
"""
from __future__ import annotations

import csv
import glob
import gzip
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from wattbot.common import digest  # noqa: E402
from wattbot import native_c2_challenger as c2  # noqa: E402

R = ROOT / "outputs/research"
OUT = R / "failure_candidate_comparison"
REQ = OUT / "requests"
LEDGERS = {  # cohort -> (run dir, ledger list key, candidate prefix)
    "stage8d_A_vs_DP": ("native_ab_a_vs_d/run_20261121T202047Z_final_b78a5c5b", "run_request_entries",
                        "run_20261121T202047Z_final_b78a5c5b_"),
    "stage8f_multiarm": ("native_multiarm_fresh_cohort/run_20261121T211524Z_multiarm_9539c7dc", "physical_attempts",
                         "run_20261121T211524Z_multiarm_9539c7dc_"),
    "stage9_A_vs_B": ("stage9_native_ab/stage9_native_ab_20261122T021512Z_4e7622ab", "physical_requests", None),
    "stage9_B_BD_BF": ("stage9_b_bd_bf_native/stage9_b_bd_bf_253cc83f_666bd47f", "physical_attempts",
                       "stage9_b_bd_bf_253cc83f_666bd47f_"),
    "option_c_B_BD_BF": ("full_development_evaluation/paid_runs/option_c_6e7b8f003a29", "physical_attempts",
                         "option_c_6e7b8f003a29_"),
}
WORD = re.compile(r"[a-z0-9]+(?:\.[0-9]+)?")


def norm_words(text: str) -> list[str]:
    return WORD.findall(text.casefold().replace(",", ""))


def shingles(words, n=5):
    return {" ".join(words[i:i + n]) for i in range(max(0, len(words) - n + 1))}


def quotes(supporting: str) -> list[str]:
    found = [m.strip() for m in re.findall(r"[\"“](.{25,}?)[\"”]", supporting or "", re.S)]
    if not found and supporting and not re.match(r"(?i)^\s*(fig|figure|table)\b", supporting):
        tail = supporting.split(":", 1)[-1].strip()
        if len(tail) >= 25:
            found = [tail]
    return found


def probe(body: dict, ref: dict) -> dict:
    user = body["messages"][1]["content"]
    cited = set(c2.REF_ID.findall(user))
    gold = set(json.loads(ref["ref_id"].replace("'", '"'))) if ref["ref_id"].startswith("[") else {ref["ref_id"]}
    gold = {g for g in gold if g and g != "is_blank"}
    words = norm_words(user)
    have = shingles(words)
    coverage = 0.0
    for q in quotes(ref["supporting_materials"]):
        qs = shingles(norm_words(q))
        if qs:
            coverage = max(coverage, len(qs & have) / len(qs))
    answer_literal = bool(ref["answer_value"]) and ref["answer_value"] not in ("is_blank",) and \
        re.sub(r"[\[\]\s]", "", ref["answer_value"]) in user.replace(",", "")
    figure_based = bool(re.search(r"(?i)\bfig(?:ure)?\.?\s*\d", ref["supporting_materials"] or ""))
    table_based = bool(re.search(r"(?i)\btable\s*[ivx\d]", ref["supporting_materials"] or ""))
    docs = "ALL" if gold and gold <= cited else ("SOME" if gold & cited else ("NONE" if gold else "NO_GOLD_DOC"))
    if coverage >= 0.9:
        status = "ANSWER_EVIDENCE_IN_FINAL_REQUEST"
    elif coverage >= 0.5:
        status = "PARTIAL_ANSWER_EVIDENCE"
    elif docs in ("ALL", "SOME"):
        status = "DOCUMENT_RETRIEVED"
    else:
        status = "INSUFFICIENT_EVIDENCE"
    return {"gold_documents": sorted(gold), "gold_documents_in_request": docs, "quote_coverage": round(coverage, 3),
            "quote_available": bool(quotes(ref["supporting_materials"])), "answer_literal_in_request": answer_literal,
            "figure_based_reference": figure_based, "table_based_reference": table_based, "evidence_status": status,
            "wire_bytes": len(c2.wire_bytes(body))}


def historical_requests(registry):
    """Exact archived physical requests for failing post-8D historical arms (digest-verified)."""
    dirs = [Path(d) for d in glob.glob(str(R / "backbone_api_budget/**/"), recursive=True)]
    wanted = {(r["experiment"], r["question_id"], r["arm"]) for r in registry
              if r["experiment"] in LEDGERS and r["classification"] != "NOT_EVALUATED"}
    for exp, (run, key, prefix) in LEDGERS.items():
        ledger = json.loads((R / run / "BUDGET_LEDGER.json").read_text(encoding="utf-8-sig"))
        entries = ledger.get(key) or next(v for v in ledger.values() if isinstance(v, list) and v
                                          and isinstance(v[0], dict) and "number" in v[0])
        for a in entries:
            cand = a.get("candidate", "")
            if a.get("status") != "completed" or cand.endswith("planner"):
                continue
            arm = cand[len(prefix):] if prefix and cand.startswith(prefix) else cand.rsplit("_", 1)[-1]
            if (exp, a["question_id"], arm) not in wanted:
                continue
            for d in dirs:
                p = d / f"request-{int(a['number']):04d}.json"
                if p.is_file():
                    body = json.loads(p.read_text(encoding="utf-8-sig"))
                    if digest(body) == a["request_hash"]:
                        yield exp, a["question_id"], arm, body, str(p.relative_to(ROOT))
                        break


def main() -> int:
    target = OUT / "EVIDENCE_COVERAGE_COMPARISON.csv"
    if target.exists():
        raise SystemExit("Evidence comparison exists; never overwrite")
    with (OUT / "HISTORICAL_FAILURE_REGISTRY.csv").open(encoding="utf-8", newline="") as handle:
        registry = list(csv.DictReader(handle))
    qids = {r["question_id"] for r in registry} | {"q496"}
    with (ROOT / "data/raw/train_QA.csv").open(encoding="utf-8-sig", newline="") as handle:
        refs = {r["id"]: r for r in csv.DictReader(handle) if r["id"] in qids}
    built = {json.loads(l)["question_id"] + "|" + json.loads(l)["candidate"]: json.loads(l)
             for l in (REQ / "CANDIDATE_REQUESTS.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()}
    rows = []
    for exp, qid, arm, body, path in historical_requests(registry):
        rows.append({"level": "HISTORICAL_PHYSICAL_REQUEST", "question_id": qid, "experiment": exp, "candidate": arm,
                     "request_source": path, "ledger_request_sha256": digest(body), "query_source": "historical",
                     **probe(body, refs[qid])})
    with gzip.open(REQ / "CANDIDATE_REQUEST_BODIES.jsonl.gz", "rt", encoding="utf-8") as handle:
        for line in handle:
            item = json.loads(line)
            meta = built[item["question_id"] + "|" + item["candidate"]]
            extra = {k: meta.get(k) for k in ("c2_spans", "figure_decision", "figure_reason", "figure_inserted",
                                              "matches_archived_physical_request")}
            rows.append({"level": "OFFLINE_CURRENT_CANDIDATE", "question_id": item["question_id"],
                         "experiment": ";".join(meta["experiments"]), "candidate": item["candidate"],
                         "request_source": "requests/CANDIDATE_REQUEST_BODIES.jsonl.gz",
                         "ledger_request_sha256": meta["ledger_request_sha256"], "query_source": meta["query_source"],
                         **probe(item["body"], refs[item["question_id"]]),
                         **{k: json.dumps(v, ensure_ascii=False) if isinstance(v, (list, dict)) else v
                            for k, v in extra.items()}})
    for meta in built.values():
        if meta["status"] != "BUILT":
            rows.append({"level": "OFFLINE_CURRENT_CANDIDATE", "question_id": meta["question_id"],
                         "experiment": ";".join(meta["experiments"]), "candidate": meta["candidate"],
                         "evidence_status": "REQUEST_BUILD_FAILED", "request_source": meta.get("error")})
    fields = []
    for r in rows:
        fields += [k for k in r if k not in fields]
    with target.open("w", encoding="utf-8", newline="") as handle:
        w = csv.DictWriter(handle, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)
    print(len(rows), "rows")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
