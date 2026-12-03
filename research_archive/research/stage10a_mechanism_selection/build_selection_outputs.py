from __future__ import annotations

import csv
import hashlib
import json
import pathlib
import platform
import subprocess
import sys
from datetime import datetime, timezone

ROOT = pathlib.Path(__file__).resolve().parents[3]
OUT = pathlib.Path(__file__).resolve().parent
ST10 = ROOT / "outputs/research/stage10a_evidence_fidelity"
PA = ROOT / "outputs/research/stage10a_parallel_audit"
FAIL = ROOT / "outputs/research/full_development_evaluation/failure_audit"
RUN = ROOT / "outputs/research/full_development_evaluation/paid_runs/option_c_6e7b8f003a29"


def sha(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_csv(path: pathlib.Path) -> list[dict[str, str]]:
    csv.field_size_limit(20_000_000)
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def write_csv(path: pathlib.Path, rows: list[dict], fields: list[str] | None = None) -> None:
    if fields is None:
        fields = list(rows[0])
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    completion_path = ST10 / "COMPLETION_RECEIPT.json"
    parallel_path = PA / "AUDIT_RECEIPT.json"
    completion = json.loads(completion_path.read_text(encoding="utf-8-sig"))
    parallel = json.loads(parallel_path.read_text(encoding="utf-8-sig"))
    current_c2 = {r["question_id"]: r for r in read_csv(ST10 / "EVIDENCE_COVERAGE_COMPARISON.csv")}
    source_recovery = {r["question_id"]: r for r in read_csv(ST10 / "SOURCE_RECOVERY_BEFORE_AFTER.csv")}
    historical = {r["question_id"]: r for r in read_csv(PA / "CONTEXT_ABLATION_COMPARISON.csv")}
    bm25_rows = read_csv(OUT / "BM25_DEPTH_WORKLOAD.csv")
    if len(current_c2) != 24 or len(historical) != 24:
        raise RuntimeError("Expected exactly 24 frozen questions in both evidence tables")

    # Freeze the exact code, dataset, source, index, and campaign artifacts read.
    paths = [
        "wattbot/stage10a_evidence_recovery.py",
        "repro/stage10a/run_offline.py",
        "repro/stage10a/write_reports.py",
        "tests/test_stage10a_evidence_recovery.py",
        "wattbot/retrieval.py",
        "wattbot/sparse.py",
        "wattbot/structure_aware.py",
        "wattbot/evidence_gap_recovery.py",
        "wattbot/requirement_query_expansion.py",
        "data/processed/parse_manifest.json",
        "data/processed/parsed_documents.jsonl",
        "indexes/bm25/manifest.json",
        "indexes/bm25/chunks.jsonl",
        "outputs/research/full_development_evaluation/failure_audit/QUESTION_FAILURE_MATRIX.csv",
        "outputs/research/full_development_evaluation/failure_audit/AUDIT_REPORT.md",
        "outputs/research/full_development_evaluation/paid_runs/option_c_6e7b8f003a29/PLANNER_FREEZE.json",
        "outputs/research/full_development_evaluation/paid_runs/option_c_6e7b8f003a29/actual_context_assembly/PROMPT_AND_EVIDENCE.jsonl",
        "outputs/research/full_development_evaluation/paid_runs/option_c_6e7b8f003a29/actual_context_assembly/RETRIEVAL_AND_SELECTION_TRACE.jsonl",
        "outputs/research/full_development_evaluation/paid_runs/option_c_6e7b8f003a29/REQUEST_SIZE_AUDIT_LIVE.csv",
        "outputs/research/full_development_evaluation/paid_runs/option_c_6e7b8f003a29/BUDGET_LEDGER.json",
        "outputs/research/full_development_evaluation/paid_runs/option_c_6e7b8f003a29/CAMPAIGN_COMPLETION_RECEIPT.json",
        "outputs/research/stage10a_evidence_fidelity/COMPLETION_RECEIPT.json",
        "outputs/research/stage10a_evidence_fidelity/IMPLEMENTATION_REPORT.md",
        "outputs/research/stage10a_evidence_fidelity/EVIDENCE_COVERAGE_COMPARISON.csv",
        "outputs/research/stage10a_evidence_fidelity/SOURCE_RECOVERY_BEFORE_AFTER.csv",
        "outputs/research/stage10a_evidence_fidelity/PROMPT_SIZE_AND_LATENCY.csv",
        "outputs/research/stage10a_evidence_fidelity/SOURCE_SPAN_CANDIDATES.jsonl",
        "outputs/research/stage10a_evidence_fidelity/FIGURE_FIDELITY_REPORT.md",
        "outputs/research/stage10a_evidence_fidelity/REGRESSION_TEST_REPORT.md",
        "outputs/research/stage10a_evidence_fidelity/FRESH_PAIRED_EVALUATION_PLAN.md",
        "outputs/research/stage10a_parallel_audit/AUDIT_RECEIPT.json",
        "outputs/research/stage10a_parallel_audit/CONTEXT_ABLATION_COMPARISON.csv",
        "outputs/research/stage10a_mechanism_selection/measure_bm25_depth.py",
        "outputs/research/stage10a_mechanism_selection/build_selection_outputs.py",
        "outputs/research/stage10a_mechanism_selection/BM25_DEPTH_WORKLOAD.csv",
        "outputs/research/stage10a_mechanism_selection/test_selection_outputs.py",
        "data/papers/greenserv2026.pdf",
        "data/papers/shen2024.pdf",
        "data/papers/xia2024.pdf",
        "data/papers/fu2024.pdf",
    ]
    frozen_failure_rows = read_csv(FAIL / "QUESTION_FAILURE_MATRIX.csv")
    archived_requests = {}
    paths.extend(
        "outputs/research/backbone_api_budget/allocations/canonical_option_c_6e7b8f003a29/"
        f"request-{int(r['BD_physical_attempt_number']):04d}.json"
        for r in frozen_failure_rows
    )
    for row in frozen_failure_rows:
        req_rel = (
            "outputs/research/backbone_api_budget/allocations/canonical_option_c_6e7b8f003a29/"
            f"request-{int(row['BD_physical_attempt_number']):04d}.json"
        )
        body = json.loads((ROOT / req_rel).read_text(encoding="utf-8-sig"))
        body_bytes = json.dumps(body, ensure_ascii=False).encode("utf-8")
        baseline_hash = hashlib.sha256(body_bytes).hexdigest()
        if baseline_hash != current_c2[row["question_id"]]["baseline_request_sha256"]:
            raise RuntimeError(f"Frozen C0 serialized request hash mismatch: {row['question_id']}")
        archived_requests[row["question_id"]] = {"path": req_rel, "serialized_sha256": baseline_hash, "serialized_bytes": len(body_bytes)}
    paths.extend(
        f"outputs/research/full_development_evaluation/paid_runs/option_c_6e7b8f003a29/planner/{p.name}"
        for p in sorted((RUN / "planner").glob("q*.json"))
    )
    hashes = {p: sha(ROOT / p) for p in paths}
    expected_code = completion["implementation_file_sha256"]
    for p, expected in expected_code.items():
        if hashes[p] != expected:
            raise RuntimeError(f"Implementation receipt mismatch: {p}")
    for name, expected in completion["deliverables_sha256"].items():
        p = ST10 / name
        if sha(p) != expected:
            raise RuntimeError(f"Stage 10A completion receipt mismatch: {name}")

    c2_mismatches = [q for q in sorted(current_c2)
                     if historical[q]["C2_FIXED_request_hash"] != current_c2[q]["recovered_request_sha256"]]
    c2_match = [q for q in sorted(current_c2) if q not in c2_mismatches]
    if c2_mismatches != ["q244", "q286", "q478", "q568"]:
        raise RuntimeError(f"Unexpected prior/current C2 reconciliation: {c2_mismatches}")

    status = subprocess.run(["git", "status", "--short"], cwd=ROOT, capture_output=True, text=True).stdout.splitlines()
    worktrees = subprocess.run(["git", "worktree", "list", "--porcelain"], cwd=ROOT, capture_output=True, text=True).stdout.splitlines()
    frozen = {
        "receipt_type": "offline_mechanism_selection_frozen_input_and_builder_receipt",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "decision_status": "STAGE10A_MECHANISM_BLOCKED",
        "workspace": str(ROOT),
        "recorded_git_commit": subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip(),
        "python": {"executable": str(ROOT / ".step5-local-env/Scripts/python.exe"), "version": sys.version, "platform": platform.platform()},
        "worktrees_at_freeze": worktrees,
        "git_status_at_freeze": status,
        "parallel_audit_original_snapshot_is_historical": True,
        "parallel_audit_stage10a_code_hashes_match_current_completion_receipt": True,
        "parallel_audit_c2_prompt_hashes_matching_current": c2_match,
        "parallel_audit_c2_prompt_hashes_not_matching_current": c2_mismatches,
        "current_stage10a_completion_receipt_sha256": sha(completion_path),
        "current_stage10a_receipt_status": completion["status"],
        "C0_archived_request_reconstruction": {"matched": len(archived_requests), "expected": 24, "per_question": archived_requests},
        "provider_calls": 0,
        "label_reads_by_controls": 0,
        "frozen_source_and_code_hashes_sha256": hashes,
        "prior_parallel_audit_receipt_sha256": sha(parallel_path),
        "focused_test": {"command": ".step5-local-env\\Scripts\\python.exe -m pytest -q -p no:cacheprovider --basetemp=outputs/research/stage10a_mechanism_selection/.pytest_tmp tests/test_stage10a_evidence_recovery.py", "passed": 5, "failed": 0},
        "no_current_writer_identified": "No Python/pythonw process was visible and only the main worktree was listed; process inspection cannot establish the identity of another Codex/editor session. Shared production and Stage 10A inputs were therefore read-only throughout.",
        "limitations": ["No compatible tokenizer verified", "No immutable receipt exists for the original BD context builder/packing executable", "The four mismatched prior/current C2 rows are excluded from matched comparisons"]
    }
    (OUT / "FROZEN_IMPLEMENTATION_RECEIPT.json").write_text(json.dumps(frozen, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    # Comparison rows deliberately mark candidate-only BM25 evidence as partial.
    questions = sorted(current_c2)
    simple_rows = []
    for q in questions:
        c = current_c2[q]
        old = historical[q]
        for config in ["C0_BD", "N_DIRECT_CANDIDATE_NEIGHBOR", "K_BM25_TOPK_80", "K_BM25_TOPK_100", "K_BM25_TOPK_120", "C2_STAGE10A"]:
            row = {"question_id": q, "configuration": config, "measurement_status": "NOT_MEASURED_AT_SERIALIZED_PROMPT_LEVEL", "request_sha256": "", "request_bytes": "", "added_bytes": "", "required_evidence_status": "NOT_INDEPENDENTLY_SCORED"}
            if config == "C0_BD":
                row.update(measurement_status="FROZEN_BASELINE", request_sha256=c["baseline_request_sha256"], request_bytes=c["baseline_request_bytes"], added_bytes=0)
                if q == "q220": row["required_evidence_status"] = "EVIDENCE_COMPLETE_ABSTENTION_CONTROL"
                elif q == "q516": row["required_evidence_status"] = "MISSING_RESULT_SENTENCE"
                elif q == "q482": row["required_evidence_status"] = "30K_GPU_HOURS_PRESENT_96_H100_OPERAND_MISSING"
                elif q == "q565": row["required_evidence_status"] = "FIGURE_GEOMETRY_MISSING"
            elif config == "N_DIRECT_CANDIDATE_NEIGHBOR":
                if q in ("q516", "q482", "q565", "q220"):
                    row["required_evidence_status"] = {"q516":"candidate page/chunk exists; neighbor policy not run through serializer", "q482":"distant p6 operand is not a local source neighbor of visible p2", "q565":"text neighbors cannot supply chart geometry", "q220":"no evidence recovery required"}[q]
            elif config.startswith("K_BM25_TOPK_"):
                k = int(config.rsplit("_", 1)[1])
                counts = [int(x["positive_candidate_count"]) for x in bm25_rows if x["question_id"] == q and int(x["top_k"]) == k]
                if len(counts) != 3: raise RuntimeError(f"Missing BM25 measurement rows for {q}/{k}")
                row["retrieved_positive_candidates_total"] = sum(counts)
                if q == "q482": row["required_evidence_status"] = "PAGE6_CHUNK_DISCOVERED_BY_QUERY_2_AT_K120;_SERIALIZATION_UNVERIFIED"
                elif q == "q516": row["required_evidence_status"] = "ANSWER_SPAN_CHUNK_RANK44_ON_QUERY_1;_SERIALIZATION_UNVERIFIED"
            elif config == "C2_STAGE10A":
                row.update(measurement_status="FROZEN_C2_OUTPUT_HASH_VERIFIED", request_sha256=c["recovered_request_sha256"], request_bytes=c["recovered_request_bytes"], added_bytes=c["request_growth_bytes"], required_evidence_status=c["selection_diagnostics"])
                row["provenance_integrity"] = "Stage10A receipt records source SHA/text SHA/bbox; original text appended verbatim"
            row.setdefault("retrieved_positive_candidates_total", "")
            row.setdefault("provenance_integrity", "NOT_ASSESSED")
            row["historical_C1_FIXED_page_parent_result"] = ""
            if q in ("q516", "q482"):
                row["historical_C1_FIXED_page_parent_result"] = "FAILED_TO_RECOVER; historical matched C1/C2 hashes agree for this row" if old["C2_FIXED_request_hash"] == c["recovered_request_sha256"] else "EXCLUDED_INCONSISTENT_C2_SNAPSHOT"
            elif q in c2_mismatches:
                row["historical_C1_FIXED_page_parent_result"] = "EXCLUDED_INCONSISTENT_C2_SNAPSHOT"
            simple_rows.append(row)
    write_csv(OUT / "SIMPLE_CONTROL_COMPARISON.csv", simple_rows)

    diffs = [
        {"question_id":"q516","requirement":"same-paper result sentence for largest-model baseline comparison","C0":"absent from serialized prompt","N":"not executed through frozen serializer; candidate-neighbor feasibility is positive but unmeasured","K80":"indexed candidate chunk ranks 44 for planner query 1; prompt inclusion not demonstrated","K120":"candidate available; prompt inclusion not demonstrated","C2":"recovered verbatim from GreenServ physical p.8, box15; request hash matches historical C2","first_verified_loss":"prompt/context selection after retrieval; result source span exists in indexed page/chunk and authenticated PDF text","source_span_id":"greenserv2026:pdf8:box15","source_sha256":source_recovery["q516"]["source_sha256"],"source_text_sha256":source_recovery["q516"]["source_text_sha256"]},
        {"question_id":"q482","requirement":"number of GPUs and its study scope, paired with 30,000 H100 GPU-hours","C0":"30,000 H100 GPU-hours present; 96 H100 count absent","N":"local neighbor expansion cannot bridge p2 to p6; no serialized test","K80":"96-H100 source chunk is below top80 for query 2","K100":"below top100 for query 2","K120":"96-H100 source chunk retrieved at rank116 for query 2; prompt inclusion not demonstrated","C2":"recovered verbatim from Shen physical p.6, box3; request hash matches historical C2","first_verified_loss":"source candidate is not selected/serialized in baseline prompt; source text and indexed chunk exist","source_span_id":"shen2024:pdf6:box3","source_sha256":source_recovery["q482"]["source_sha256"],"source_text_sha256":source_recovery["q482"]["source_text_sha256"]},
        {"question_id":"q565","requirement":"bar/category/axis geometry for requested Mixtral runtime","C0":"OCR/context does not expose verified geometry","N":"not applicable to text-only neighboring spans","K80/K100/K120":"BM25 text search cannot recover geometry","C2":"no span selected; geometry remains missing","first_verified_loss":"PDF figure representation / text extraction; geometry not available as usable text","source_span_id":"", "source_sha256":completion["source_pdf_sha256"]["xia2024"],"source_text_sha256":""},
        {"question_id":"q220","requirement":"evidence completeness control; abstention decision policy","C0":"evidence complete","N":"not required","K80/K100/K120":"not required","C2":"no span selected","first_verified_loss":"reasoning/proof-policy, not retrieval","source_span_id":"","source_sha256":"","source_text_sha256":""},
    ]
    write_csv(OUT / "EVIDENCE_RECOVERY_DIFFERENCES.csv", diffs)

    c1 = read_csv(PA / "CONTEXT_ABLATION_COMPARISON.csv")
    c1_lat = [float(r["C1_FIXED_assembly_latency_seconds"]) for r in c1]
    c1_growth = [int(r["C1_FIXED_added_bytes"]) for r in c1]
    c2_growth = [int(r["request_growth_bytes"]) for r in current_c2.values()]
    c2_lat_rows = read_csv(ST10 / "PROMPT_SIZE_AND_LATENCY.csv")
    rows = []
    for name, points, bytes_added, note in [
        ("C0_BD", 0.0, 0, "Frozen requests; no construction overhead measured in this audit"),
        ("N_DIRECT_CANDIDATE_NEIGHBOR", None, None, "Not run through frozen context serializer"),
        ("K_BM25_TOPK_80", sum(float(x["median_cpu_seconds"]) for x in bm25_rows if int(x["top_k"])==80), 0, "72 planner queries x 3 repetitions; retrieval only"),
        ("K_BM25_TOPK_100", sum(float(x["median_cpu_seconds"]) for x in bm25_rows if int(x["top_k"])==100), 0, "72 planner queries x 3 repetitions; retrieval only"),
        ("K_BM25_TOPK_120", sum(float(x["median_cpu_seconds"]) for x in bm25_rows if int(x["top_k"])==120), 0, "72 planner queries x 3 repetitions; retrieval only"),
        ("C1_FIXED_PAGE_PARENT_HISTORICAL", sum(c1_lat), sum(c1_growth), "Historical prior C1; not promoted to direct-neighbor control; four C2 rows inconsistent"),
        ("C2_STAGE10A_CURRENT", completion["local_recovery_latency_seconds_total"], completion["total_request_growth_bytes"], "Frozen Stage10A completion receipt; tokens unknown"),
    ]:
        rows.append({"configuration":name,"questions":24,"planner_queries":72 if name.startswith("K_") else "","request_growth_bytes_total":bytes_added if bytes_added is not None else "NOT_MEASURED","local_wall_or_cpu_seconds_total":f"{points:.6f}" if points is not None else "NOT_MEASURED","context_construction_latency_seconds_per_question":f"{points/24:.6f}" if points is not None and name in ("C1_FIXED_PAGE_PARENT_HISTORICAL","C2_STAGE10A_CURRENT") else "NOT_MEASURED","extra_BM25_candidates_total":({80:0,100:1440,120:2880}.get(int(name.rsplit('_',1)[1]),"") if name.startswith("K_") else ""),"request_tokens":"UNKNOWN_NO_COMPATIBLE_LOCAL_TOKENIZER","peak_memory_delta":"NOT_MEASURED","note":note})
    write_csv(OUT / "COST_AND_LATENCY_COMPARISON.csv", rows)

    (OUT / "REGRESSION_CHECKS.md").write_text(f"""# Regression checks\n\n- Focused Stage 10A suite rerun in the pinned project environment: **5 passed**.\n- Audit artifact integrity suite: **4 passed**; combined pinned-environment run: **9 passed**.\n- Current Stage 10A implementation hashes exactly match its completion receipt. Current report/data hashes also match that receipt.\n- Current C2 recovered request hashes match the previous parallel-audit C2 rows for **20/24** questions; mismatches are `q244`, `q286`, `q478`, and `q568`. Those four prior comparisons are excluded.\n- Current C2 itself records **24/24 exact baseline prompt prefix and frozen answer-contract tail preservation**, zero provider calls, and two selected source spans. This verifies prompt preservation, not all-question evidence completeness.\n- The previous parallel audit reports zero baseline prompt displacement under its historical C1 and C2 builders, but its four-row C2 mismatch means that global comparison is not accepted as a current matched regression result.\n- The historical C1 page-parent policy failed to recover q516 and q482 with 10,000 added bytes; q516 added 9,881 bytes and q482 added 1,996 bytes. It is not the requested direct-candidate-neighbor policy.\n- No N or K output has been fed through an authenticated, frozen downstream serializer/packer. Therefore baseline retention, displacement, irrelevant/duplicate additions, final request hash, and regressions for those controls are **not measured**.\n- `q220` is retained as a reasoning/proof-policy control; q565 remains a separate figure-geometry case.\n- No thresholds were tuned against development labels; no labels were read by the control code.\n\nExact input and implementation hashes are in `FROZEN_IMPLEMENTATION_RECEIPT.json`.\n""", encoding="utf-8")

    (OUT / "FRESH_NATIVE_EVALUATION_PROTOCOL.md").write_text("""# Prospective fresh native evaluation protocol (not authorized or executed)\n\n## Cohort and freeze\n\nUse a newly selected, previously untouched development cohort only. Exclude all 24 questions from `option_c_6e7b8f003a29`, all questions exposed to mechanism development, and any reserved blind holdout. Freeze cohort IDs, independent source requirements, the exact selected mechanism and the matched BD baseline before any provider call. A data-owner check is required to establish the eligible cohort size N; it was not frozen in this audit.\n\nRun paired arms with the same question, planner output and other settings: (1) BD native-only baseline; (2) BD plus the selected evidence-recovery mechanism. Share one planner result per question across the paired arms only if the existing campaign policy permits it. Conservative physical-call count is **3N** (N planner + 2N answer calls), with no cache-deduplication credit. If planners are already validly frozen and reusable, the answer-only increment is **2N**. No proof calls are included; if proof is required by the current campaign protocol, add the exact authorized proof count before freezing.\n\nFor a 24-question illustration only, 72 physical calls would be required with fresh planner calls and no answer-request deduplication. This is not the selected cohort and these 24 are exposed, so they must not be reused.\n\n## Metrics and accounting\n\nPrimary: Answer Accuracy, Official Score, paired wins/losses/ties, incorrect nonblank regressions. Secondary: Citation F1, independently verified evidence completeness, exact serialized input/output tokens, context overhead, inference latency and cost. Freeze one compatible provider tokenizer/accounting method and model context limit. The local Stage 10A receipt reports token counts as `UNKNOWN_NO_COMPATIBLE_LOCAL_TOKENIZER`; request bytes cannot substitute. Therefore a valid worst-case token exposure or cost ceiling cannot currently be computed. This is a release blocker for paid evaluation.\n\n## Budget and authorization\n\nThe completed campaign report records remaining campaign authorization of $1.934672180 and SharedBudget working/hard capacity of $0.683102219/$0.883102219 at campaign completion. Those historical balances are not new authorization for this experiment. The audit made no budget changes or calls. Obtain a new campaign-scoped authorization and reconcile it against the current append-only SharedBudget immediately before any future run.\n\n## Required next gate\n\nFirst complete the frozen N and K serializer comparisons below. Then freeze the untouched cohort, exact provider tokenizer/accounting, context guard, maximum output tokens, proof policy, and campaign-scoped cap. Execute no native calls until a reviewed preflight proves `3N` worst-case calls and token exposure fit the authorized cap.\n""", encoding="utf-8")

    (OUT / "SELECTED_MECHANISM.json").write_text(json.dumps({
        "status":"STAGE10A_MECHANISM_BLOCKED",
        "selected_mechanism":"INSUFFICIENT_EVIDENCE",
        "reason":"The required N direct-candidate-neighbor and K bounded-BM25 controls were not reconstructed through the exact frozen downstream prompt serializer/packer. The earlier all-24 simple page-parent comparison is historical and four current C2 output hashes differ. K measured candidate discovery/workload only, not serialized context. A complete-evidence audit for all 24 is also unavailable.",
        "verified_partial_findings":{"C2_q516":"recovered; current and historical recovered request hashes match", "C2_q482":"recovered; current and historical recovered request hashes match", "K_q482":"verified 96-H100 source chunk rank 116 for planner query 2 at top_k=120; baseline K80 excludes it", "q565":"upstream figure geometry remains unavailable as verified text", "q220":"evidence-complete reasoning/proof-policy control"},
        "required_next_artifact":"An immutable receipt plus executable replay entry point for the exact campaign BD candidate-to-serialized-prompt pipeline, including frozen retrieval/index/packer configuration, accepted wire request hashes, and deterministic focused tests. Rerun N and K against the current Stage10A output snapshot; do not compare the four mismatched historical C2 rows.",
        "provider_calls":0,"gold_answers_used_by_builders":False
    },indent=2)+"\n",encoding="utf-8")

    (OUT / "MECHANISM_SELECTION_REPORT.md").write_text(f"""# Stage 10A final mechanism selection — blocked pending matched controls\n\n**Status: `STAGE10A_MECHANISM_BLOCKED`**\n\n## Decision\n\nProvisional decision: **`INSUFFICIENT_EVIDENCE`**. Stage 10A C2 is source-authenticated and its current frozen output reproduces the two detailed recoveries, but this gate requires matched N and K runs through the exact serialized prompt pipeline. Those runs are not available. Do not accept a final mechanism or authorize native evaluation on this record.\n\n## Integrity reconciliation\n\nThe repository was at commit `{frozen['recorded_git_commit']}` with one listed Git worktree and pre-existing working-tree edits. No Python/PythonW writer process was visible; this does not establish whether another editor/Codex session exists. No shared input was edited. Current Stage 10A implementation hashes match its completion receipt exactly; all current Stage 10A report/data hashes also match. We reconstructed all **24/24 C0 serialized request bodies** from the archived wire request artifacts and matched their hashes to the current Stage 10A baseline hashes. Its receipt records 24 prompts, two selected spans, 0 provider calls, 0 label reads, 24/24 exact prompt prefix/tail preservation, and five focused tests passing. The focused test suite was rerun here: **5 passed**.\n\nThe parallel audit snapshot was an earlier generated output revision. Its implementation hashes match the final implementation, but the current Stage 10A recovered request hashes differ from the parallel audit for `q244`, `q286`, `q478`, and `q568`; the other 20 match. The four mismatched rows are excluded from fair comparisons. Historical receipts were left unchanged. Current source and code hashes are frozen in `FROZEN_IMPLEMENTATION_RECEIPT.json`.\n\n## Verified evidence findings\n\n- **q516:** C0 prompt lacks GreenServ physical page 8 box 15, whose authenticated text contains the result comparison. The source span is in the current index corpus as a page-8 chunk and BM25 retrieves that chunk at rank 44 for planner query 1, but the frozen baseline prompt does not serialize it. Current C2 appends the original span verbatim (1,122 request bytes); its output request hash matches the historical C2 row. Historical page-parent C1 added 9,881 bytes and did not recover the fact. Direct candidate-neighbor recovery is plausible, but is not measured through the frozen serializer.\n- **q482:** C0 contains 30,000 H100 GPU-hours but lacks the 96-H100 count and its study scope. The authenticated source span is Shen physical page 6 box 3. A same-document indexed chunk containing the 96-H100 passage is retrieved at BM25 rank 116 for planner query 2: it is absent at K=80 and present at K=120. That is candidate discovery only. It was not in the baseline prompt, and no result shows it passes the unchanged selector/packer at K=120. Nearby-span expansion from the visible p.2 passage cannot bridge to p.6. Current C2 appends the original source span (1,276 bytes); its request hash matches historical C2. Historical page-parent C1 added 1,996 bytes and did not recover the operand.\n- **q565:** OCR/context does not expose verified bar geometry. Neither more text neighbors, deeper BM25 text retrieval, nor C2 establishes the exact chart value. Treat as upstream visual/figure extraction.\n- **q220:** Preserve as an evidence-complete abstention control. Its issue is reasoning/proof policy rather than retrieval.\n\n## Control measurements and limits\n\n`SIMPLE_CONTROL_COMPARISON.csv` distinguishes current C0/C2 outputs, the requested N policy (not yet serialized), and K candidate discovery at K=80/100/120. `COST_AND_LATENCY_COMPARISON.csv` reports Stage 10A's measured 2,398 added bytes and 19.552267 seconds local construction time, plus the BM25 workload. The BM25-only workload covered 72 genuine planner queries, three repetitions at each K: summed median CPU time was approximately 0.35 seconds at each depth; candidate return volume rose from 5,760 at K80 to 7,200 at K100 and 8,640 at K120. These are retrieval-only values; process peak memory and serialized prompt changes were not measured. Byte counts are not token counts.\n\nThe historical all-24 page-parent comparison is not a substitute for N and its C2 artifacts have the four-row snapshot mismatch described above. It found q516/q482 recovery failures and zero baseline displacement, but is labeled historical. Evidence completeness is not verified for all 24: the earlier audit independently reviewed only four diagnostic/control cases and explicitly left physical-page verification for the other 20 pending. No full-24 CompleteEvidenceRate is claimed.\n\n## Code and source locations\n\nStage 10A selection/serialization logic is in `wattbot/stage10a_evidence_recovery.py` (`select_recovery_spans`, authenticated span loading, and bounded insertion); the 24-request replay is in `repro/stage10a/run_offline.py`; receipt/report assertions are in `repro/stage10a/write_reports.py`. Generic query concept gates exist, but a static search found no q516/q482 identifiers in the selector or runner. The report writer contains diagnostic assertions for those two known source cases; these are validation/reporting code, not candidate-selection branches. The original retrieval depth API is `wattbot/retrieval.py` / `wattbot/sparse.py`, whose `HybridSearch` default depth is 80. Source references: GreenServ physical PDF p.8 box15; Shen physical PDF p.2 for the training compute figure and p.6 box3 for cluster scope; Xia et al. physical PDF p.5 Fig.5 for q565.\n\n## Criteria assessment\n\n| Criterion | Finding |\n|---|---|\n| Provenance fidelity | C2 additions are original authenticated spans with source hashes/page/bbox; focused provenance tests pass. |\n| Baseline preservation | Current C2 prompt prefix/tail preserved 24/24. N/K serializer retention is unmeasured. |\n| Required evidence recovered | C2 recovers q516 and q482; q565 remains unrecovered. N and K prompt-level benefit is unknown. |\n| Context/retrieval cost | C2 growth and construction time measured. K candidate workload measured; token cost and packer cost unknown. |\n| No answer leakage | Stage 10A receipt says zero label reads; BM25 builders use frozen planner queries only. |\n| Determinism | C2 tests include bounded deterministic append; no repeated N/K prompt replay available. |\n| Reproducibility | Five Stage 10A focused tests pass; exact BD builder/packer receipt and tests are missing. |\n\n## What can be concluded\n\nSimple page-parent expansion was insufficient on the historical q516/q482 comparisons. q516 may be solvable by a candidate-neighbor policy because its indexed source chunk exists and is retrieved under one frozen query. q482 requires cross-page, same-paper scope-aware completion, or a K+unchanged-packer pathway that demonstrably serializes the p.6 passage. Current evidence cannot choose between those routes. Do not expand Stage 10A beyond its current opt-in mechanism until N/K are measured.\n\nThe final go/no-go requires: (1) an immutable receipt and deterministic replay entry point for the campaign BD candidate-to-request builder; (2) current-snapshot N and K runs for all 24 with matched hard guards and source-span logs; (3) resolve the four old/current C2 prompt hash differences; (4) complete independent evidence requirements for all 24. Until then, mechanism selection and native evaluation are blocked.\n\nOffline evidence availability does not measure answer accuracy, Official Score, citation quality, or hidden-test generalization.\n""", encoding="utf-8")

    # Report names required by the user are written before the final artifact hash list.
    print("written", sorted(p.name for p in OUT.iterdir() if p.is_file()))


if __name__ == "__main__":
    main()
