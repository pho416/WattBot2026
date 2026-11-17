# WattBot 2026 — GPU Server Takeover, Faithful SOTA Backbone Duel & Accuracy Optimization

## Mission

We are migrating the primary WattBot 2026 development environment from Windows to a Linux GPU server.

After validating the migration, continue the existing scientific RAG research and implementation toward the strongest possible WattBot 2026 system.

**Target: Top 1, with at least 90% answer accuracy as an aspirational research objective, not a guaranteed outcome.**

We have already invested substantial work into KohakuRAG, PaperQA2, indexing, benchmark analysis, numerical verification and source-native execution.

**DO NOT restart the project, rebuild completed work unnecessarily or create another partially implemented hybrid architecture.**

Proceed from the actual existing state.

---

# Part 0 — Workspace Ownership and Migration Safety

## Environment

Primary development environment:

`/mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026`

GPU server:

`gpu154-4029GPTRT2`

Linux user:

`utrg-tribc`

Original Windows workspace:

`E:\WattBot2026`

GitHub private repository:

`https://github.com/pho416/WattBot2026.git`

## Critical ownership policy

**The Linux GPU server is intended to become the single authoritative development workspace.**

The original Windows workspace is a frozen reference/backup.

Do not assume access to Windows paths from the Linux server.

Do not instruct or initiate simultaneous edits to both workspaces.

Do not automatically synchronize, reset, pull, merge, commit or push either repository.

The server must first pass migration and integrity verification.

## Known migration state

The project has already been transferred to the server.

Confirmed:

- `wattbot/`, `tests/` and `Score.py` exist.
- Git repository exists on branch `main`.
- Current Git HEAD was reported as `fc986c1`.
- GitHub private origin is configured.
- 122 scientific PDFs are present.
- `indexes/` exists.
- Kohaku native index exists under `outputs/research/backbone_duel_20261114/kohaku_index`, approximately 867 MB.
- Several PaperQA Tantivy index directories exist.
- Historical benchmark and research artifacts exist.
- The transferred project occupies approximately 3.3 GB.

The Git working tree contains approximately:

- 19 modified/other tracked files
- 12 deleted tracked files
- 41 untracked files

These changes may represent important research progress.

**Preserve them exactly.**

Forbidden without explicit authorization:

- `git reset --hard`
- `git clean -fd`
- Destructive checkout
- Replacing the working tree with GitHub HEAD
- Deleting historical outputs
- Overwriting saved benchmark requests/responses
- Commit or push
- Reinitializing the Git repository

## Task 0.1 — Verify the actual execution environment

Confirm:

1. Linux hostname, username and current working directory.
2. Correct project directory.
3. Git branch, HEAD, status and remote.
4. Available disk space and applicable storage quota.
5. Existing Conda/Python environments.
6. GPU model, CUDA driver and VRAM availability.
7. Available GPU allocation permissions.
8. Existing research artifacts and checkpoint files.
9. Any active processes that may be writing to the project.

Do not assume free VRAM means permission to use a shared GPU.

## Task 0.2 — Preserve the migrated state

Before editing source:

- Capture the Git status and file manifests.
- Preserve all tracked and untracked source changes.
- Create a recoverable snapshot of the current source state and relevant configuration, excluding secrets and unnecessary large data duplication.
- Record hashes of critical research artifacts.
- Identify any incomplete or corrupted archive transfers.
- Preserve original indexes, evaluation data and API accounting artifacts.

If the original Windows state cannot be inspected directly, explicitly distinguish verified server facts from unverified Windows parity.

Do not claim full source parity without a valid comparison.

## Task 0.3 — Verify migration completeness

Check:

- Scientific PDF corpus
- Kohaku native index
- PaperQA Tantivy index
- Index metadata
- Document IDs and source anchors
- Native source repositories
- Pinned upstream commit references
- Saved benchmark checkpoints
- Saved responses and pricing receipts
- Shared API budget ledger
- Research reports
- Existing tests and executable entry points

Inspect the actual locations of files instead of assuming Windows paths work on Linux.

Do not rebuild a working index simply because its path changed.

**Migration Gate:** Do not proceed to architecture modification until the existing project is recoverable and all critical artifacts are accounted for.

---

# Part 1 — Linux Python and CUDA Environment

Set up a compatible Python environment on the Linux GPU server.

First inspect the actual project requirements, lockfiles, Python version constraints and existing dependencies.

Use a dedicated Conda or virtual environment.

Do not modify system Python or the shared base environment.

## GPU constraints

The server contains NVIDIA RTX 2080 Ti GPUs with approximately 11 GB VRAM each.

Account for:

- No native BF16 support
- Limited per-device VRAM
- FP16 compatibility
- CUDA/PyTorch compatibility
- Batch-size limits
- Sequence-length limits
- GPU scheduling and shared-user workloads

Do not assume multiple GPUs automatically provide a shared VRAM pool.

Do not allocate all available GPUs without authorization.

## Runtime verification

Verify:

1. Python environment imports required modules.
2. PyTorch detects CUDA when required.
3. Existing BGE, Jina and reranking checkpoints are located or reproducibly obtainable.
4. Kohaku native index loads on Linux.
5. PaperQA Tantivy index loads on Linux.
6. A controlled local retrieval query succeeds for each available backbone.
7. Source IDs, document mappings and evidence anchors remain correct.

If Windows-generated native artifacts are incompatible with Linux, identify the exact incompatibility before proposing a rebuild.

Prefer preserving already validated artifact contents.

Do not use paid LLM APIs during environment setup.

---

# Part 2 — Resume Existing Research, Not a New Project

Read the existing research artifacts before modifying the architecture.

Prioritize:

- `outputs/research/backbone_duel_20261114/`
- Existing backbone comparison reports
- Existing fidelity reports
- Existing runtime traces
- Existing progress/confirmation checkpoints
- `outputs/benchmark/retrieval_diagnosis.md`
- `outputs/benchmark/evidence_comparison.json`
- `outputs/benchmark/evaluation.json`
- Existing Kohaku and PaperQA runtime adapters
- Existing tests and saved predictions

Identify which previous research phases are already complete.

## Known findings

The historical WattBot benchmark achieved:

- Official score: 0.40625
- Answer accuracy: 0.375
- Citation F1: 0.375
- Ten false abstentions

Previous forensics found:

- Seven unit/scale verifier issues resolved in offline replay
- Two generation/evidence-contract failures
- One figure-related evidence fidelity failure

Do not conflate those historical errors with the current backbone implementation state.

PaperQA2 has previously demonstrated source-native ingestion and Tantivy retrieval over 122 PDFs and 10,765 chunks.

However, earlier reports indicated that complete PaperQA2 agentic planning, evidence scoring, synthesis and stopping had not yet been validated.

Newer artifacts may contain additional progress. Inspect them before drawing conclusions.

Also inspect any previous interrupted end-to-end evaluations, particularly the failed `q565` response and its ledger.

Do not rerun already charged requests merely because the execution environment changed.

---

# Part 3 — Complete the Faithful Backbone Duel

We have selected two principal candidates:

**A — KohakuRAG**

**B — PaperQA2**

The repaired WattBot implementation remains the control.

Our research principle is:

**Faithful reproduction → Controlled comparison → Backbone selection → Failure-driven improvement → End-to-end validation.**

## KohakuRAG requirements

Preserve its actual relevant source-native mechanisms:

- Document hierarchy construction
- Sentence/paragraph representations
- Embedding generation and parent propagation
- Multi-query retrieval
- Candidate scoring and aggregation
- Native frequency/score reranking
- BM25 augmentation when configured
- Parent/child expansion
- Tree-aware deduplication
- Context ordering and truncation
- Answer generation
- Citation and recovery behavior
- Ensemble/voting where genuinely active and feasible

Do not replace its core mechanics with generic RRF, flat-chunk neighbor expansion or unrelated rerankers merely for implementation convenience.

## PaperQA2 requirements

Preserve the source-native execution:

- Document ingestion
- Native index and search interfaces
- Agent configuration
- Planning and tool invocation
- Iterative evidence gathering
- Evidence extraction and scoring
- Context preparation
- Answer synthesis
- Citation attribution
- Recovery, retries and stopping behavior

Do not substitute WattBot's verifier or planner without documenting and measuring the behavioral change.

## Faithful reproduction criteria

For every critical mechanism, verify:

- Exact upstream source path and commit
- Actual caller and execution order
- Input/output contracts
- State and metadata
- Dependencies
- Configuration
- Evidence provenance
- Runtime behavior
- Deviations from the upstream implementation

If required upstream sources are absent from Linux, locate existing transferred copies or determine the exact pinned commits needed.

Do not clone an arbitrary latest revision or silently substitute a simplified implementation.

Respect upstream licensing.

**Fidelity Gate:** Each candidate must either have a verified end-to-end executable path or an explicit, source-grounded blocker.

---

# Part 4 — Controlled Backbone Comparison

Use the full 122-PDF corpus for offline retrieval comparisons.

Before paid evaluation, run offline fidelity and retrieval tests for both candidates.

Measure:

- Document recall
- Exact supporting-passage recall
- Evidence coverage
- Multi-source and multi-operand coverage
- Context ordering
- Context truncation
- Parent/child evidence fidelity
- Table and figure evidence availability
- Citation anchor correctness
- CPU/GPU latency and memory
- Indexing and storage costs

Do not infer passage coverage from document recall alone.

Use permitted development questions.

Do not use gold references as retrieval hints.

Do not inspect locked/frozen evaluation material.

The previously exposed 16 questions are regression/debugging data, not independent holdout evidence.

## End-to-end comparison

When all prerequisites pass, compare:

1. Repaired WattBot control
2. Faithful KohakuRAG
3. Faithful PaperQA2

Use the official scorer without modifying `Score.py`.

Use comparable questions and model settings wherever methodologically appropriate.

Report paired per-question results and confidence limitations.

Do not select a winner solely from an aggregate score on a small exposed sample.

If evidence is insufficient, report a provisional engineering choice and the smallest valid discriminating experiment.

---

# Part 5 — Analyze Mechanisms and Select One Backbone

Analyze the interactions responsible for the strengths and weaknesses of each candidate.

Compare:

- Parsing and document structure
- Index representation
- Query planning
- Sparse/dense search
- Ranking
- Context reconstruction
- Evidence scoring
- Iterative search/recovery
- Numerical reasoning
- Citation handling
- Verification
- Abstention

Distinguish overlapping mechanisms from complementary ones.

If both systems implement competing retrieval methods, do not automatically combine them.

If one provides superior retrieval and another provides complementary downstream evidence handling, investigate compatibility.

Every proposed integration must have:

1. A demonstrated purpose.
2. A diagnosed failure it addresses.
3. A complete mechanism contract.
4. Compatible upstream/downstream interfaces.
5. A measurable accuracy hypothesis.
6. Targeted tests.
7. A controlled ablation.
8. A rollback plan.

Prefer one coherent backbone over a collection of partially compatible techniques.

Preserve the control baseline.

---

# Part 6 — Scientific and Numerical Reasoning

Once a primary backbone is selected, improve scientific answer correctness.

Investigate relevant mechanisms from existing references, including:

- BensonAnalyst
- TableRAG
- TAT-QA
- Program-of-Thoughts

Prioritize:

- Decimal-safe computation
- Unit conversion and dimensional consistency
- Thousand/million/billion scaling
- Percentage versus percentage-point semantics
- Scientific notation
- Ratios and rates
- Significant figures
- Multi-step calculations
- Exact operand selection
- Year/geography/scenario alignment
- Table cell and footnote grounding
- Boolean/categorical verification
- Citation provenance

Use deterministic tools for arithmetic and conversions wherever possible.

Never silently change the scale or meaning of source values.

Every computed answer must preserve its source operands, units and operations.

Create focused tests for known failure categories.

---

# Part 7 — Multimodal Scientific PDF Improvement

After a coherent backbone has been established, investigate specialized evidence processing.

Potential sources include:

- TableRAG
- M3DocRAG
- HippoRAG
- Relevant multimodal scientific document systems

These are candidates, not mandatory modules.

## Tables

Preserve cells, headers, merged regions, captions, footnotes, units and source coordinates.

## Figures

Support raster images, vector figures, chart regions, axes, legends, captions and visual relationships.

Distinguish locating a figure from reading numeric values accurately.

Do not assume OCR alone is sufficient.

Do not invent precise values from visual estimates.

## Equations

Preserve mathematical structure, indices, exponents, fractions, symbols and source location.

## Evidence contract

Preserve document IDs, pages, source regions, evidence types, captions, parent relationships, extraction methods and uncertainty.

Integrate specialized adapters without breaking the selected backbone's evidence flow.

Measure each new module independently.

Do not introduce a large multimodal system unless it addresses demonstrated failures.

---

# Part 8 — Global OpenRouter Budget and Paid Evaluation

The maximum authorization for newly permitted WattBot inference is **$2.00 total**.

This is a global limit across KohakuRAG, PaperQA2, the control baseline and any additional authorized evaluation calls.

Previous historical spending must remain accounted for separately.

No paid inference may occur during migration, setup, source auditing, development or offline testing.

Before paid evaluation, establish one persistent budget guard covering:

- Planning LLM calls
- Agent tool calls
- Evidence scoring
- Parallel summarization
- Synthesis
- Recovery calls
- Retries
- Failed requests
- Concurrent operations

Verify pricing and reserve a conservative worst-case cost before each request.

Enforce cumulative costs across every candidate.

Prefer retaining a $0.20 safety reserve.

Never assume a local per-run budget flag provides global protection without verifying its implementation.

Do not expose API keys in logs, source files, prompts or committed artifacts.

If the API key is unavailable in the actual execution process, do not bypass the restriction by copying secrets into code.

If the global budget cannot be enforced reliably, stop before calling paid APIs.

Do not double-charge previously completed predictions.

---

# Part 9 — Final Validation

Validate the selected system from PDF ingestion through official answer serialization.

Check:

- Parsing integrity
- Native index fidelity
- Retrieval accuracy
- Evidence reconstruction
- Evidence sufficiency
- Numerical correctness
- Multimodal evidence handling
- Citation attribution
- Abstention
- Output schema
- Failure recovery
- Runtime stability
- Reproducibility
- API cost

Report improvements using actual measurements.

Target at least 90% answer accuracy, but never claim this result without valid evaluation.

Do not access protected locked/frozen questions to reach the target.

Do not implement question-specific hacks.

If the target remains unmet, report the dominant remaining failures and highest-value experiments.

---

# Execution Policy

You are authorized to inspect, configure, implement and run offline tests in the Linux GPU workspace.

Proceed autonomously through feasible phases.

Preserve work continuously through recoverable local artifacts.

Do not delete or replace valid prior work.

Do not introduce unnecessary new versioned project structures.

Do not create parallel WattBot codebases.

Do not commit, push, force-pull or reset Git.

Do not modify `Score.py`.

Do not alter historical benchmarks or protected evaluation datasets.

Do not run paid inference until all safety and budgeting gates pass.

Do not assume Codex proxy errors are resolved merely by using a GPU server.

If a migration, permission, dependency, source-fidelity or cost-control blocker is encountered, diagnose it and make safe progress where possible.

Do not claim a blocked or unexecuted stage is complete.

## Deliverables

Maintain concise, source-grounded reports in the existing `outputs/research/` structure.

Report:

1. Migration integrity and Linux readiness.
2. GPU/Python environment status.
3. Native KohakuRAG and PaperQA2 reproduction status.
4. Offline backbone comparison.
5. Actual end-to-end comparison, if permitted.
6. Selected primary backbone and evidence supporting it.
7. Compatible improvements implemented.
8. Numerical and multimodal fidelity results.
9. Tests, regressions and current limitations.
10. Actual API spending and remaining budget.
11. Reproduction instructions.
12. Next highest-value experiment.

## Final Objective

**Produce one coherent WattBot 2026 architecture, using the strongest empirically supported backbone, preserving exact scientific evidence, and improving accuracy through validated complementary mechanisms.**

Do not optimize for the number of modules or architectural sophistication.

Optimize for demonstrated answer correctness, source fidelity, citation quality, reliable numerical reasoning and reproducibility.

**First verify the migrated Linux workspace. Then continue the existing research from its actual latest checkpoint—not from Phase 1 again.**