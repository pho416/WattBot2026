"""Validate Stage 10A offline outputs and write concise audit reports."""
from __future__ import annotations

import csv
import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "outputs/research/stage10a_evidence_fidelity"
RUN = ROOT / "outputs/research/full_development_evaluation/paid_runs/option_c_6e7b8f003a29"
REQUESTS = ROOT / "outputs/research/backbone_api_budget/allocations/canonical_option_c_6e7b8f003a29"


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def csv_rows(path: Path) -> list[dict]:
    csv.field_size_limit(10_000_000)
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def source_blocks(prompt: str, doc: str) -> list[str]:
    return [m.group(0) for m in re.finditer(
        rf"(?s)\[ref_id={re.escape(doc)}\](.*?)(?=\n---|\Z)", prompt)]


def excerpt(text: str, pattern: str, width: int = 400) -> str:
    match = re.search(pattern, text, re.I)
    if not match:
        return "NOT_PRESENT"
    return re.sub(r"\s+", " ", text[max(0, match.start()-width//2):match.end()+width//2]).strip()


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    coverage = csv_rows(OUT / "EVIDENCE_COVERAGE_COMPARISON.csv")
    sizes = csv_rows(OUT / "PROMPT_SIZE_AND_LATENCY.csv")
    by_q = {r["question_id"]: r for r in coverage}
    if len(coverage) != 24 or len(by_q) != 24:
        raise SystemExit("Expected all 24 unique frozen campaign questions")
    manifest = json.loads((ROOT / "data/processed/parse_manifest.json").read_text(encoding="utf-8-sig"))
    docs = {r["doc_id"]: r for r in manifest["documents"]}
    ledger = json.loads((RUN / "BUDGET_LEDGER.json").read_text(encoding="utf-8-sig"))
    attempts = {a["question_id"]: a for a in ledger["physical_attempts"]
                if a.get("candidate") == "option_c_6e7b8f003a29_BD" and a.get("status") == "completed"}
    if len(attempts) != 24:
        raise SystemExit("Frozen BD request mapping does not have 24 completed calls")

    # Validate the exact inserted boundary, source hashes and request ceilings.
    marker = "\n\nReturn STRICT JSON with the following keys, in this order:"
    selected_questions = []
    source_records = [json.loads(line) for line in
                     (OUT / "SOURCE_SPAN_CANDIDATES.jsonl").read_text(encoding="utf-8").splitlines()]
    source_by_id = {(x["question_id"], x["source_span_id"]): x for x in source_records}
    for qid, row in by_q.items():
        attempt = attempts[qid]
        original = json.loads((REQUESTS / f"request-{int(attempt['number']):04d}.json")
                              .read_text(encoding="utf-8-sig"))
        baseline = original["messages"][1]["content"]
        recovered = row["recovered_user_prompt"]
        base_head, base_tail = baseline.split(marker, 1)
        if not recovered.startswith(base_head) or not recovered.endswith(marker + base_tail):
            raise SystemExit(f"Baseline prompt changed outside insertion point: {qid}")
        if row["baseline_evidence_preserved"] != "True":
            raise SystemExit(f"Baseline evidence preservation flag failed: {qid}")
        selected = json.loads(row["recovered_span_ids"])
        for span_id in selected:
            span = source_by_id.get((qid, span_id))
            if not span or span["selected"] is not True:
                raise SystemExit(f"Selected span lacks source audit record: {qid}/{span_id}")
            if docs.get(span["document_id"], {}).get("source_sha256") != span["source_sha256"]:
                raise SystemExit(f"Selected source hash differs from frozen parse manifest: {qid}/{span_id}")
        if selected:
            selected_questions.append(qid)
        if int(row["recovered_request_bytes"]) > int(row["request_limit_bytes"]):
            raise SystemExit(f"Request exceeds internal byte ceiling: {qid}")
    if selected_questions != ["q482", "q516"]:
        raise SystemExit(f"Unexpected supplement footprint: {selected_questions}")

    # Source-signature audit: only inspect frozen requests and authenticated source spans.
    cases = [
        ("q516", "greenserv2026", 8, r"(?:energy consumption.{0,80}64%|largest.{0,80}64%)"),
        ("q482", "shen2024", 6, r"\b96\s+H100s\b"),
        ("q565", "xia2024", 5, r"Sparse\s*\(bsz\s*=\s*1\)"),
    ]
    before_after = []
    for qid, doc, page, signature in cases:
        attempt = attempts[qid]
        body = json.loads((REQUESTS / f"request-{int(attempt['number']):04d}.json")
                          .read_text(encoding="utf-8-sig"))
        base = body["messages"][1]["content"]
        after = by_q[qid]["recovered_user_prompt"]
        base_doc = " ".join(source_blocks(base, doc))
        after_doc = " ".join(source_blocks(after, doc))
        source_record = next((x for x in source_records
                              if x["question_id"] == qid and x["document_id"] == doc
                              and x["physical_page"] == page and x["selected"]), None)
        if qid in {"q516", "q482"} and (not source_record or not re.search(signature, source_record["original_text"], re.I)):
            raise SystemExit(f"Expected authenticated recovery signature missing: {qid}")
        before_after.append({
            "question_id": qid, "document_id": doc, "physical_page": page,
            "baseline_signature_present": bool(re.search(signature, base_doc, re.I)),
            "recovered_signature_present": bool(re.search(signature, after_doc, re.I)),
            "source_span_id": source_record["source_span_id"] if source_record else "NONE",
            "source_sha256": source_record["source_sha256"] if source_record else docs[doc]["source_sha256"],
            "source_text_sha256": source_record["text_sha256"] if source_record else "UNKNOWN_NO_TEXT_SPAN_EXPOSED",
            "source_excerpt": source_record["original_text"] if source_record else "NO_AUTHENTICATED_TEXT_SPAN_FOR_FIGURE_GEOMETRY",
            "baseline_excerpt": excerpt(base_doc, signature),
            "recovered_excerpt": excerpt(after_doc, signature),
            "outcome": ("SOURCE_TEXT_RECOVERED" if qid in {"q516", "q482"}
                        else "FIGURE_GEOMETRY_STILL_INCOMPLETE"),
        })
    fields = list(before_after[0])
    with (OUT / "SOURCE_RECOVERY_BEFORE_AFTER.csv").open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields); writer.writeheader(); writer.writerows(before_after)

    sizes_num = [int(r["request_growth_bytes"]) for r in sizes]
    latency = [float(r["local_recovery_latency_seconds"]) for r in sizes]
    max_final = max(int(r["recovered_request_bytes"]) for r in coverage)
    report = f"""# Stage 10A implementation report

## Scope and result

An opt-in, text-only evidence completion prototype was built as `BD_EVIDENCE_RECOVERY`. It is not imported by the canonical runtime, does not alter B/BD, does not calculate answers, and does not read labels. Its runner replays the 24 frozen BD wire requests and source artifacts locally; it made zero provider calls.

The method scans at most four source documents already present in the BD prompt, authenticates each PDF against the frozen parse manifest, and considers only original text spans on pages represented by the model-visible BD context. A narrowly defined same-document hardware-count complement may scan other pages of that same already-visible paper. Selection requires a novel numeric quantity, a compatible answer unit (except the explicit hardware-count operand), source/query anchors, and the requested measure concept. It appends at most two source spans/10,000 serialized bytes, preserves the exact baseline prompt around a single insertion point, and rejects requests over 256,000 bytes.

## Offline comparison

- Frozen questions replayed: {len(coverage)}/24.
- Independently source-backed answer-bearing additions: q516 and q482 (2 spans total); q565 remains incomplete.
- On the independently annotated diagnostics, q516's energy-consumption comparison changed from answer-bearing source sentence absent to present; q482's required operand exposure changed from 1/2 (30,000 GPU-hours only) to 2/2 (adds the same-paper 96-H100 count). q565 remains without verified bar geometry. For the other 21 questions, no independent Stage 10A sufficiency annotations were created; they are assessed for preservation and context changes, not labeled as complete/incomplete.
- Other selected spans: 0. The final selector rejected the previously observed unrelated percentage passages and a redundant q478 table paragraph.
- Baseline prompt preservation: all 24/24 retained their exact original prefix and frozen answer-contract tail; only the two bounded additions changed.
- Request growth: {sum(sizes_num)} bytes total, {max(sizes_num)} bytes maximum per question; max final request {max_final} bytes, below the existing 256,000-byte guard.
- Local construction/extraction time: {sum(latency):.3f} seconds total ({sum(latency)/len(latency):.3f} seconds/question average; {max(latency):.3f} seconds maximum). This includes local PDF span extraction/cache work, not inference latency.
- Model token counts: UNKNOWN; this environment has no verified compatible tokenizer. UTF-8 byte counts are not token counts and do not independently prove provider context-window fit.

The result demonstrates better source-span availability for two independently source-verified failure mechanisms only. It does not demonstrate answer-accuracy, citation, or Official Score improvement because no new generations were run.

## Integrity

Every appended span is an original parser-position text span with document ID, physical page, PDF SHA-256, text SHA-256, and source bbox. Existing citations are retained. No figure geometry or table relation was synthesized. q565 remains explicitly incomplete. See `SOURCE_RECOVERY_BEFORE_AFTER.csv`, `EVIDENCE_COVERAGE_COMPARISON.csv`, and `PROMPT_SIZE_AND_LATENCY.csv`.
"""
    (OUT / "IMPLEMENTATION_REPORT.md").write_text(report, encoding="utf-8")

    figure = """# Figure fidelity report

q565 asks for the approximate time represented by the `Sparse (bsz=1)` bar in the upper Mixtral panel of Xia et al. (2024), physical PDF page 5, Fig. 5. The frozen BD prompt contains extracted/OCR plot labels, axis tick strings, panel names and `RMSE` annotations. It does not preserve a reliable mapping from a bar's pixel extent to the y-axis scale. The existing `_page_spans` path in `src/wattbot/retrieval/source_spans.py` emits authenticated text spans and excludes image geometry; its returned metadata is not a vector-graphics chart model. The Stage 10A text-only recovery therefore adds no q565 value and labels the evidence incomplete.

The original authenticated PDF and its manifest hash remain the source of truth. No numeric estimate was inferred from OCR ordering, bar height, or an image-only visual guess. A future figure-specific path would need independently validated coordinate-to-axis calibration with the original page geometry and would require a separate prospective evaluation; this stage does not implement it.
"""
    (OUT / "FIGURE_FIDELITY_REPORT.md").write_text(figure, encoding="utf-8")

    operands = """# Multi-operand completeness

q482's frozen BD request contains the authenticated Shen et al. JetMoE-8B passage with `30,000 H100 GPU hours` (physical PDF p.2), but it does not expose the paper's training cluster size. The original PDF's physical p.6 states: `We conduct training on a cluster containing 12 nodes and 96 H100s.` The recovered span `shen2024:pdf6:box3` is source-hash authenticated, in the same already-cited document, and adds the missing distinct operand without bringing in a number from another study. The recovery layer does not divide, convert, or otherwise calculate the answer.

The q482 prompt now contains both source-backed quantities and retains the original context verbatim. This is measured operand-completeness improvement, not a new answer result. The source's scope is JetMoE-8B's training cluster; the supplement does not assert that a GPU-hour is a wall-clock hour or introduce an answer value.

The only other selected addition, q516, is a one-span text-completion case, not a multi-operand case. No other question received numerical supplementation after the final measure/unit gate.
"""
    (OUT / "MULTI_OPERAND_COMPLETENESS.md").write_text(operands, encoding="utf-8")

    tests = """# Regression test report

Command (pinned environment):

```powershell
Set-Location E:\\GPU154_Export\\WattBot2026
.step5-local-env\\Scripts\\python.exe repro\\stage10a\\run_offline.py
.step5-local-env\\Scripts\\python.exe -m pytest -q tests\\test_stage10a_evidence_recovery.py
.step5-local-env\\Scripts\\python.exe repro\\stage10a\\write_reports.py
```

Focused test result: **5 passed, exit code 0**. Coverage includes PDF/manifest hash mismatch rejection, invalid span authentication rejection, measurement/unit filtering against unrelated percent passages, same-document GPU-count operand completion, exact baseline/tail preservation, deterministic byte packing and hard request bound, and rejection of OCR-only figure text as geometry evidence.

Offline integration replay: **24/24 frozen BD requests processed, 2 authenticated supplements selected, 0 provider calls, 0 labels read**. The report generator checks all 24 baseline prompt prefixes and answer-contract tails, selected span hashes against the frozen parse manifest, the exact q516/q482 source signatures, and the 256,000-byte ceiling.

First focused-test attempt: 4 passed/1 failed because the boundary test expected the packer to raise when the optional supplement exceeded its ceiling. The actual correct contract is to preserve the baseline and omit the optional span. The test was corrected to assert omission with reason `absolute_request_limit`; production behavior was unchanged. Final run: 5 passed.
"""
    (OUT / "REGRESSION_TEST_REPORT.md").write_text(tests, encoding="utf-8")

    plan = """# Fresh paired evaluation plan

## Hypothesis

On untouched questions whose authenticated source is already present in baseline context but whose answer-bearing text span or same-study operand is absent, opt-in source completion increases independently annotated model-visible evidence coverage without displacing baseline evidence or adding unsupported facts.

## Prospective protocol

1. Before labels or generation, freeze a fresh, untouched development cohort and question order. Exclude the 24 Stage 10A diagnostic questions and every prior exposed/tuning cohort; retain only questions with authorized scoring references.
2. Independently annotate sufficient source spans/alternative sufficient sets from authenticated PDFs, including document, physical page, exact source span/hash, required metric/value/operand/unit/scope and NOT_EVALUABLE/UNKNOWN states. Annotation must be independent from the recovery selector.
3. Freeze B/BD_EVIDENCE_RECOVERY configs, planner outputs, index/corpus hashes, model/provider, Stage 9 prompt, serializer, scorer, request order, byte/context limits and budget before paid calls.
4. Compare paired BD vs BD_EVIDENCE_RECOVERY. Reuse each question's shared planner output. Use identical question, model settings, prompt contract and citations. Freeze predictions before reading labels; score with unchanged `Score.py`.
5. Report complete evidence-set rate, required-source-span coverage, baseline evidence retention, source/hash/page fidelity, irrelevant additions, request bytes and true token usage if compatible tokenizer/provider usage is available, latency, Answer Accuracy, Official Score, Citation F1, paired correctness wins/losses/ties, false abstentions, and incorrect nonblank regressions.

## Cohort and cost

Use the largest defensible fresh scorable cohort permitted by eligible unseen questions and a prospectively computed worst-case budget. The current 24-question set is exposed and cannot validate generalization. Do not substitute it. Reuse authenticated planner results only if the frozen planner/cache protocol explicitly permits it for the fresh cohort; otherwise budget one planner request and two answer requests per question.

No paid budget is authorized by Stage 10A. A planning reference is **about $0.047 observed**: the completed 24-question campaign recorded $0.046824344 for 73 planner/native requests (24 planners and 49 unique answer requests); the full campaign spent $0.065327820 after its separate eight-call proof phase. The new paired run would use 24 planners and 48 answer calls if all questions are eligible, so $0.047 is an empirical workload proxy, not a worst-case quote. A prospective $0.10 hard cap is a reasonable planning target only if a fresh preflight proves the model/provider maximum-token exposure fits it. Before any separate authorization, calculate the true worst-case from exact serialized requests, verified route prices, maximum output tokens, planner calls, RunBudget and live SharedBudget. If that upper bound exceeds $0.10, do not dispatch under that proposed cap. UTF-8 bytes are not tokens.

## Acceptance / rejection

Accept as an experimental challenger only if source annotations are independently verifiable, all baseline evidence is retained, supplement provenance is complete, answer-bearing evidence coverage improves on the predeclared eligible denominator, and there is no unsupported source relation. For native quality, require nonnegative paired answer accuracy and no material citation/Official Score regression, with no increase in incorrect nonblank answers; interpret small cohorts as directional. Reject/retain BD if additions are mostly irrelevant/redundant, evidence coverage does not improve, any source identity fails, or a correctness regression is observed. No candidate promotion follows from this diagnostic prototype alone.
"""
    (OUT / "FRESH_PAIRED_EVALUATION_PLAN.md").write_text(plan, encoding="utf-8")

    audit = (ROOT / "outputs/research/full_development_evaluation/failure_audit/COMPLETION_RECEIPT.json")
    audit_obj = json.loads(audit.read_text(encoding="utf-8-sig"))
    candidate_hash = sha(ROOT / "configs/inference/candidate.json")
    scorer_hash = sha(ROOT / "Score.py")
    if candidate_hash != audit_obj["candidate_sha256_unchanged"] or scorer_hash != audit_obj["official_scorer_sha256"]:
        raise SystemExit("Candidate or official scorer fingerprint differs from completed audit receipt")
    files = ["IMPLEMENTATION_REPORT.md", "SOURCE_RECOVERY_BEFORE_AFTER.csv",
             "EVIDENCE_COVERAGE_COMPARISON.csv", "FIGURE_FIDELITY_REPORT.md",
             "MULTI_OPERAND_COMPLETENESS.md", "PROMPT_SIZE_AND_LATENCY.csv",
             "REGRESSION_TEST_REPORT.md", "FRESH_PAIRED_EVALUATION_PLAN.md",
             "SOURCE_SPAN_CANDIDATES.jsonl"]
    implementation_files = ["src/wattbot/evidence/same_document_recovery.py",
                            "archive/repro/stage10a/run_offline.py",
                            "archive/repro/stage10a/write_reports.py",
                            "tests/test_stage10a_evidence_recovery.py"]
    receipt = {
        "status": "STAGE10A_OFFLINE_COMPLETED",
        "run_id": "stage10a_evidence_fidelity",
        "offline_only": True,
        "provider_calls": 0,
        "label_reads": 0,
        "frozen_campaign": "option_c_6e7b8f003a29",
        "questions_replayed": len(coverage),
        "selected_question_ids": selected_questions,
        "selected_spans": 2,
        "unselected_questions": 22,
        "baseline_prompt_preservation": "24/24 exact prefix and frozen-tail preserved",
        "total_request_growth_bytes": sum(sizes_num),
        "max_final_request_bytes": max_final,
        "request_byte_limit": 256000,
        "token_counts": "UNKNOWN_NO_COMPATIBLE_LOCAL_TOKENIZER",
        "local_recovery_latency_seconds_total": round(sum(latency), 6),
        "local_recovery_latency_seconds_max": round(max(latency), 6),
        "candidate_sha256": candidate_hash,
        "candidate_sha256_matches_pre_audit_receipt": True,
        "score_py_sha256": scorer_hash,
        "score_py_sha256_matches_authorized_receipt": True,
        "source_pdf_sha256": {doc: docs[doc]["source_sha256"] for doc in
                              ("greenserv2026", "shen2024", "xia2024")},
        "frozen_prediction_sha256": audit_obj["frozen_prediction_sha256"],
        "frozen_prompt_evidence_sha256": audit_obj["frozen_prompt_evidence_sha256"],
        "focused_tests": {"command": ".step5-local-env\\Scripts\\python.exe -m pytest -q tests\\test_stage10a_evidence_recovery.py",
                          "passed": 5, "failed": 0, "exit_code": 0},
        "runner_command": ".step5-local-env\\Scripts\\python.exe repro\\stage10a\\run_offline.py",
        "runner_exit_code": 0,
        "deliverables_sha256": {name: sha(OUT / name) for name in files},
        "implementation_files": implementation_files,
        "implementation_file_sha256": {name: sha(ROOT / name) for name in implementation_files},
        "preexisting_candidate_worktree_change_preserved": True,
        "no_production_candidate_or_scientific_runtime_changes": True,
        "decision": "Offline evidence propagation improved on two verified diagnostic failures; native accuracy/generalization not measured.",
    }
    (OUT / "COMPLETION_RECEIPT.json").write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    print("STAGE10A_REPORTS_OK questions=24 selected=2 tests=5 candidate_unchanged=true provider_calls=0")


if __name__ == "__main__":
    main()
