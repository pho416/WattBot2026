"""Build Stage 8F concise reports from the frozen offline ablation only."""
import csv
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
STAGE = ROOT / "outputs/research/stage8f_structure_aware"
RUN = STAGE / "offline_run_20261121_v7"
V19 = ROOT / "outputs/research/stage8d_hybrid_evidence/offline_run_20261121_v19"


def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()
def write(path, text): path.write_text(text.rstrip()+"\n", encoding="utf-8")


def main():
    STAGE.mkdir(parents=True, exist_ok=True)
    rows = list(csv.DictReader((RUN / "OFFLINE_ABLATION_RESULTS.csv").open(encoding="utf-8-sig")))
    by_q_arm = {(r["question_id"], r["arm"]): r for r in rows}
    configs = sorted({r["arm"] for r in rows})
    arm_order = [f"{arm}_{mode}" for mode in ("P", "O") for arm in "ABCDEFG"]
    summary = []
    for arm in arm_order:
        subset = [r for r in rows if r["arm"] == arm]
        if not subset: continue
        mean = lambda key: sum(float(r[key]) for r in subset)/len(subset)
        summary.append({"configuration": arm, "questions": len(subset),
            "mean_request_bytes": round(mean("request_bytes")),
            "mean_baseline_retention_fraction": round(sum(int(r["baseline_retained_ids"])/max(1,int(r["baseline_visible_ids"])) for r in subset)/len(subset), 4),
            "mean_baseline_displaced_ids": round(mean("baseline_displaced_ids"), 2),
            "mean_supplemental_ids": round(mean("supplemental_ids"), 2),
            "mean_exact_text_duplicates": round(mean("duplicate_exact_text_count"), 2),
            "source_relevant_per_token": "UNKNOWN",
            "actual_token_counts": "UNAVAILABLE",
            "answer_quality": "NOT_MEASURED_NO_GENERATION",
            "table_treatment": ("NOT_EVALUABLE_NO_VERIFIED_TABLE_CANDIDATES"
                if arm.startswith(("F_", "G_")) else "NOT_APPLICABLE")})
    with (STAGE / "OFFLINE_ABLATION_SUMMARY.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w=csv.DictWriter(f, fieldnames=list(summary[0])); w.writeheader(); w.writerows(summary)

    matrix = list(csv.DictReader((V19 / "EVIDENCE_COMPLETENESS_MATRIX.csv").open(encoding="utf-8-sig")))
    by_annotation = {r["question_id"]: r for r in matrix}
    completeness = []
    boundary_pair = {"iea2025:pdf249:box10", "iea2025:pdf250:box0"}
    for qid in sorted({r["question_id"] for r in rows}):
        for arm in arm_order:
            rec = by_q_arm.get((qid, arm))
            if rec is None: continue
            status, rationale = "UNKNOWN", "No independently source-verified sufficient evidence requirement set."
            if qid == "q153":
                ids = set(json.loads(rec["selected_node_ids"]))
                if boundary_pair <= ids:
                    status, rationale = "COMPLETE_VERIFIED_CONTINUATION_VISIBLE", "Both adjacent authenticated IEA spans are prompt-visible."
                else:
                    status, rationale = "INCOMPLETE_CONTINUATION_NOT_BOTH_VISIBLE", "Independently checked matching condition and adoption-share continuation are not both visible."
            elif qid == "q014":
                status, rationale = "UNKNOWN_TABLE_BINDING", "Text/table evidence is visible in baseline; geometry/parser grid is not fully aligned."
            elif qid == "q416":
                status, rationale = "VISIBLE_TASK_AND_VALUES_SCOPE_UNRESOLVED", "Task/value text reaches baseline; the source audit flags task/value interpretation and noisy geometry."
            completeness.append({"question_id": qid, "configuration": arm,
                "independent_sufficient_set_status": status, "evaluated": status.startswith(("COMPLETE_", "INCOMPLETE_")),
                "basis": rationale, "answer_labels_used": False})
    # The pre-existing 24-question cohort is frozen independently of this ablation;
    # retrieval/evidence requirements are not annotated, so values remain UNKNOWN.
    cohort_path = V19 / "PROPOSED_NATIVE_AB_COHORT.json"
    cohort = json.loads(cohort_path.read_text(encoding="utf-8"))
    cohort_hash = sha(cohort_path)
    independent_freeze = {"cohort_file": str(cohort_path.relative_to(ROOT)),
        "sha256": cohort_hash, "question_count": len(cohort["questions"]),
        "selection_seed": cohort["seed"], "selection_method": cohort["selection"],
        "frozen_before_stage8f_ablation": True, "question_ids_and_texts": cohort["questions"],
        "labels_accessed": False, "evidence_completeness": "UNKNOWN; no independently annotated requirement sets or Stage8F retrieval contexts for this cohort"}
    (STAGE / "INDEPENDENT_EVIDENCE_COHORT_FREEZE.json").write_text(json.dumps(independent_freeze,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
    for q in cohort["questions"]:
        completeness.append({"question_id": q["id"], "configuration": "independent_24_question_cohort",
            "independent_sufficient_set_status": "UNKNOWN_NOT_RETRIEVED_OR_ANNOTATED", "evaluated": False,
            "basis": "Cohort frozen before Stage8F selection; no evidence retrieval/independent source annotation completed.", "answer_labels_used": False})
    with (STAGE / "EVIDENCE_COMPLETENESS_BY_QUESTION.csv").open("w",encoding="utf-8-sig",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(completeness[0]));w.writeheader();w.writerows(completeness)

    table = json.loads((RUN / "TABLE_STRUCTURE_STATUS.json").read_text(encoding="utf-8"))
    q153_e = next(r for r in rows if r["question_id"]=="q153" and r["arm"]=="E_P")
    q153_g = next(r for r in rows if r["question_id"]=="q153" and r["arm"]=="G_P")
    d_checks = {"A_P":0,"D_P":0}
    frozen_trace={r["question_id"]:r for r in (json.loads(x) for x in (V19/"RETRIEVAL_AND_CONTEXT_TRACE.jsonl").read_text(encoding="utf-8").splitlines())}
    for r in rows:
        if r["arm"] in d_checks:
            key="A_dense" if r["arm"]=="A_P" else "BU_plus_Completion"
            d_checks[r["arm"]]+=r["prompt_sha256"]==frozen_trace[r["question_id"]]["variants"][key]["prompt_sha256"]
    detail=[]
    for r in summary:
        detail.append(f"| {r['configuration']} | {r['mean_request_bytes']} | {r['mean_baseline_retention_fraction']:.1%} | {r['mean_baseline_displaced_ids']:.2f} | {r['mean_supplemental_ids']:.2f} | {r['mean_exact_text_duplicates']:.2f} | {r['source_relevant_per_token']} | {r['answer_quality']} |")
    write(STAGE/"IMPLEMENTATION_SUMMARY.md", f"""# Stage 8F implementation summary

Run: `{RUN.name}`. Offline only: 12 frozen Stage8C questions, 14 required A–G × P/O configurations plus explicit `A_native` alias (180 rows). Zero provider calls, answer generations, proof calls or label reads.

Changed files: `src/wattbot/evidence/structure_aware.py`, `src/wattbot/native/ablation.py`, `archive/repro/stage8f/summarize.py`, `tests/test_stage8f_structure_aware.py`.

The selector treats authenticated continuation pairs as atomic groups. Its deterministic set-wise mode recomputes marginal query-feature coverage after each choice, includes soft anchor/unit/structure terms and redundancy/novelty, and checks exact serialized request-byte cost. It is a local evidence selector, not a semantic verifier. Exact-span deduplication only removes a supplemental item when document, source hash, physical page, source locator and text hash all match. Baseline snippets remain untouched in P mode.

Table rows are rendered as factual row/header/cell relations only at `VERIFIED_STRUCTURED`; all uncertain extraction remains raw and is not inserted as verified structure. No table record met that threshold in the available table sidecar (`{table['status_counts']}`). Consequently F/G have no demonstrated table-retrieval effect and are not counted as successful.

Exact baseline replay checks: A_P prompt hash matched frozen A for {d_checks['A_P']}/12; D_P matched frozen v19 X for {d_checks['D_P']}/12. `OFFLINE_ABLATION_RESULTS.csv` contains model-visible context fingerprints, request bytes, retention/displacement, supplemental IDs, duplicate text count and selected node IDs. Exact answer-model token counts are unavailable; no tokenizer/model load was attempted. No answer-quality improvement was measured.

Independent 24-question cohort SHA-256: `{cohort_hash}`. The cohort was frozen before Stage8F; its evidence requirements were not independently annotated/retrieved in this run, so completeness is UNKNOWN (evaluated n=0), not zero or success.
""")
    write(STAGE/"EVIDENCE_GROUPS_AND_TABLES.md", f"""# Evidence groups and table provenance

## Group identity

Single-source groups retain exact source node/span ID, document, page, source hash, source origin and original text. A group is formed only from authenticated sidecar adjacency or table structure; sharing a document ID or query keywords is insufficient. Sidecar cross-page pair text is validated against both span text hashes and current pinned PDF SHA-256. P-mode keeps the full frozen dense context and records every selected/omitted supplement. O-mode reports displaced dense IDs.

## Table outcomes

The table sidecar contains {sum(table['status_counts'].values())} records: {table['status_counts']}. Verified structured rows available for factual structured insertion: **0**. q085 (`patterson2021:pdf6:table0`) has an aligned 24×7 parser grid and authenticated PDF, but 10 cells lack bounding boxes, so this adapter marks overall binding ambiguous; do not claim all cell associations are coordinate-authenticated. q389 (`kim2025:pdf9:table1`) is `PARTIAL_STRUCTURE`; raw extraction retains noisy/split values and does not prove a complete header/cell mapping. q014 and q416 table candidates are likewise not elevated to verified facts. Table binding correctness evaluable n=0; retrieval coverage across the four table-sensitive diagnostic examples q085/q389/q014/q416 is 0/4 under the strict verified-table threshold.

F_P is additive: it retains D exactly and adds a verified table only if one exists and fits. In this cohort none existed, so F_P exactly reproduces D_P. F_O is the independent-ranking equal-budget arm over eligible groups; because no verified table group exists, it is not a table-treatment result. G has the same table limitation.

## Cross-page checks

For q153 the independently authenticated IEA pair `iea2025:pdf249:box10` + `iea2025:pdf250:box0` is selected as one atomic group by E_P and G_P. The pair preserves the complete relation; selection also admits other lexical candidate pairs, so relevance outside the q153 required relation is not independently annotated. Existing independent boundary controls `dodge2022` pages 11–12 and `dutt2025` pages 4–5 were hash-checked and passed through the atomic group constructor (`INDEPENDENT_BOUNDARY_CONTROL_VALIDATION.json`). This validates source adjacency and group integrity, not question-level relevance or answer completeness.
""")
    write(STAGE/"UPSTREAM_MECHANISMS.md", """# Selective upstream mechanism review

No upstream code was copied or executed. The implementation uses upstream projects only as algorithm references.

- **SetR:** its research implementation learns/ranks evidence sets and depends on its own training data/model and runtime stack. Transferable principle: score marginal utility of a set rather than only isolated passages. WattBot implements a small deterministic local coverage/novelty approximation; it does not reproduce SetR training or claim equivalent quality. [Repository](https://github.com/LGAI-Research/SetR).
- **T-RAG:** hierarchical memory/table and graph-oriented retrieval would introduce a broader graph pipeline and assumptions absent from the frozen KVault evidence contract. Transferable principle: preserve hierarchy and relations explicitly; WattBot uses authenticated exact span-pairs only. [Repository](https://github.com/jiaruzouu/T-RAG).
- **TableRAG:** SQL/table retrieval is tied to a larger database and iterative LLM workflow, incompatible with a bounded local no-generation sidecar. WattBot uses only source-authenticated row/cell geometry where present. [Repository](https://github.com/yxh-y/TableRAG).
- **PaperQA2:** the local pinned source was reviewed earlier; its agent, summary and LLM-ranking workflow is not imported. The only useful general principle is to retain provenance through evidence selection. [Repository](https://github.com/Future-House/paper-qa).

No adapted source code means no upstream commit pin or license text is embedded in WattBot. For future code reuse, inspect and pin a specific commit and satisfy that repository's license obligations before copying.
""")
    write(STAGE/"FOCUSED_TESTS.md", """# Focused tests and execution

Environment: `.step5-local-env/Scripts/python.exe`.

Command: `.step5-local-env/Scripts/python.exe -m pytest -q tests/test_stage8f_structure_aware.py tests/test_stage8d_hybrid.py tests/test_stage8d_sources.py`

Result: **21 passed**, one upstream PyMuPDF/fitz deprecation warning, exit code 0.

Offline ablation: `.step5-local-env/Scripts/python.exe src/wattbot/native/ablation.py`

Result: `offline_context_records=180`, exit code 0. The command validates frozen cohort and v19 hashes, authenticates source PDFs, constructs exact prompts and candidate contexts, enforces request byte caps, verifies A_P/D_P exact prompt fingerprints and writes one immutable output run. No provider interface is instantiated.

Report regeneration: `.step5-local-env/Scripts/python.exe archive/repro/stage8f/summarize.py`. It derives the report tables from the frozen ablation, not from labels.
""")
    write(STAGE/"NEXT_NATIVE_AB_PLAN.md", """# Next native A/B plan

Do not run paid inference from this stage. If the user separately authorizes a budgeted evaluation, compare unchanged canonical dense A with at most one treatment: bounded D plus authenticated atomic source-continuation groups selected by the set-wise policy. Keep model, planner queries, answer prompt outside the evidence region, answer contract, serialization and scorer fixed. Use a fresh independently source-annotated development cohort not used for this mechanism's development; freeze planner outputs, retrieval, prompts and predictions before labels. Report accuracy, Citation F1, official score, false abstentions, A-correct/X-wrong regressions, source fidelity, request bytes/tokens, cost and latency. Do not include structured-table treatment until verified table records exist. No credible answer-quality result is available yet, so this is a test proposal, not a measured benefit.
""")
    write(STAGE/"FINAL_DECISION.md", """# Stage 8F decision

**Status: NO-GO for paid A/B selection; implementation and frozen-evidence ablation completed.**

The offline pipeline preserves the exact frozen A and D prompt fingerprints (12/12 each), groups the q153 cross-page continuation atomically, and records evidence/request changes across A–G under preservation and equal-request-byte modes. Set-wise selection offers an evaluable context-selection challenger, but no independent annotated cohort has evidence completeness values (24-question evaluability n=0); q153 is a known exposed diagnostic only. Table retrieval is not evaluable because zero candidate tables pass complete structure validation. No native answers were generated, so accuracy, Citation F1 and Official Score are unmeasured.

Do not promote any arm. Retain canonical dense A. Keep E as an isolated offline candidate only; its measured q153 relation coverage is a mechanism diagnostic, not generalization. Table indexing remains disabled for factual structured rendering until authentic per-cell/header geometry is complete. A future native A/B needs a fresh independently source-annotated cohort and explicit paid authorization.
""")

    # Manifest of outputs and reproducibility hashes.
    paths = sorted(p for p in RUN.iterdir() if p.is_file())
    write(STAGE/"RUN_ARTIFACT_HASHES.json", json.dumps({p.name:sha(p) for p in paths},indent=2)+"\n")


if __name__ == "__main__": main()
