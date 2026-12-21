# STEP 04 authoritative context inventory

Verified 2026-11-17. **Context collection only: STEP 04 is not implemented.** This report uses actual local source, configuration, Git metadata, immutable-mode SQLite schema inspection, file hashes and saved handoffs. No test collection/test execution, inference, retrieval, provider request, model load/download, dependency change, protected-label read or upstream network access occurred during this inventory. Earlier regression receipts are historical evidence, not a newly executed test result.

## 1. Verified environment and Git state

- Host: `gpu154-4029GPTRT2`; Linux user: `utrg-tribc` (verified with hostname/id).
- Workspace and Git root: `/mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026`; physical path matches.
- Branch: `main`; HEAD: `fc986c19a2c3853b58e331f41a86af065518977c`.
- Working tree: 142 short-status entries, including 12 deleted tracked paths, 19 modified tracked paths and 111 untracked entries. Untracked directory entries can contain many files. This is extensively dirty preexisting work; HEAD alone does not describe runnable WattBot source. No reset/clean/stash/commit/push was performed.
- Dedicated interpreter: `/mmlab_students/storageStudents/nguyenvd/utrg-tribc/conda_envs/wattbot2026/bin/python`; prefix: `/mmlab_students/storageStudents/nguyenvd/utrg-tribc/conda_envs/wattbot2026`. Interpreter is user-owned `utrg-tribc:utrg-tribc`; no other environment was used.
- Installed versions read via package metadata: pytest 9.2.0, kohakuvault 1.1.0, openai 2.29.0, torch 2.9.1+cpu, numpy 2.4.6, faiss-cpu 1.13.2, sentence-transformers 5.1.2, transformers 4.57.6, pymupdf 2.1. CPU-only Torch is installed; no generative semantic model runtime is verified here.
- `MASTER_SPEC.md` is absent under the program directory; no substitute was created. This inventory follows the current explicit user instructions.
- Research outputs are ignored by the existing `outputs/` rule. This report is saved on disk, not staged.

## 2. Verified local repository map

The following Git HEADs, remotes, symlink resolutions and worktree cleanliness were checked locally without fetching. A recorded research commit is not automatically a runtime-enforced pin. KohakuRAG's runtime pin is checked by [wattbot/backbone_protocol.py](../../../wattbot/backbone_protocol.py) `reference_pin`; research-only copies do not enter the canonical retriever.

| Repository | Absolute alias/location | Resolved target | Remote recorded locally | Current commit | State and role |
| --- | --- | --- | --- | --- | --- |
| crag | `/mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026/references/upstream/crag` | `/mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026/references/upstream/crag` | `https://github.com/HuskyInSalt/CRAG.git` | `de7c2961ae624a1483a138c5798e1f6d0c4fb0e0` | clean; Research reference; partial/sparse source; license not verified |
| hipporag | `/mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026/references/upstream/hipporag` | `/mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026/references/upstream/hipporag` | `https://github.com/OSU-NLP-Group/HippoRAG.git` | `d5c8329422e0a0b834a15874545cb6a74b4f9b26` | clean; Research reference; sparse source; MIT |
| ircot | `/mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026/references/upstream/ircot` | `/mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026/references/upstream/ircot` | `https://github.com/StonyBrookNLP/ircot.git` | `3c1820f698eea5eeddb4fba3c56b64c961e063e4` | clean; Research reference; recorded Step 1 revision; Apache-2.0 |
| kohakurag | `/mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026/references/upstream/kohakurag` | `/mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026/outputs/research/linux_migration_20261115/upstream/kohaku` (symlink) | `https://github.com/Kohaku-Lab/KohakuRAG.git` | `f3d27c8d24616b75508795766355632640979e5b` | clean; Runtime backbone; KOHAKU_COMMIT enforced; Apache-2.0 declared in pyproject |
| openscholar | `/mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026/references/upstream/openscholar` | `/mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026/references/upstream/openscholar` | `https://github.com/AkariAsai/OpenScholar.git` | `0e9b8fb912273d3dae39e593da86e4f6d3bf8de1` | clean; Research reference; Apache-2.0 |
| paperqa | `/mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026/references/upstream/paperqa` | `/mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026/outputs/research/linux_migration_20261115/upstream/paperqa` (symlink) | `https://github.com/Future-House/paper-qa.git` | `c692d0dfeac4a0296599f7fe21a253a58b7ac12a` | clean; Optional comparison/integration; UPSTREAM_COMMIT in paperqa_sources; Apache-2.0 |
| s2g_rag | `/mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026/references/upstream/s2g_rag` | `/mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026/references/upstream/s2g_rag` | `https://github.com/nianaaa/S2G-RAG.git` | `a891e5652a8521e4ddbea1fa76771ff6819819e7` | clean; Research reference; sparse source; license not verified |
| sure_rag | `/mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026/references/upstream/sure_rag` | `/mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026/references/upstream/sure_rag` | `https://github.com/mouwumou/SURE-RAG.git` | `fa9ec380d32eb9092512a8d00f906828b036b0fb` | clean; Research reference; Apache-2.0 |
| FinQA | `/mmlab_students/storageStudents/nguyenvd/utrg-tribc/research_upstream/FinQA` | `/mmlab_students/storageStudents/nguyenvd/utrg-tribc/research_upstream/FinQA` | `https://github.com/czyssrs/FinQA.git` | `0f16e2867befa6840783e58be38c9efb9229d742` | clean; Active hash-pinned pure row-rendering helper; MIT |
| Program-of-Thoughts | `/mmlab_students/storageStudents/nguyenvd/utrg-tribc/research_upstream/Program-of-Thoughts` | `/mmlab_students/storageStudents/nguyenvd/utrg-tribc/research_upstream/Program-of-Thoughts` | `https://github.com/wenhuchen/Program-of-Thoughts.git` | `850399c3eff8c37458a9d642c4a98df287f50f3a` | clean; Research reference; not the canonical proof runtime |
| TAT-QA | `/mmlab_students/storageStudents/nguyenvd/utrg-tribc/research_upstream/TAT-QA` | `/mmlab_students/storageStudents/nguyenvd/utrg-tribc/research_upstream/TAT-QA` | `https://github.com/NExTplusplus/TAT-QA.git` | `870accc41953dcde885aabeb963d94aabdc0fbc3` | clean; Active hash-pinned pure source-span grouping helper; MIT |

Source and pin evidence: [outputs/research/semantic_evidence_program/step1/UPSTREAM_SOURCE_MANIFEST.md](../../../outputs/research/semantic_evidence_program/step1/UPSTREAM_SOURCE_MANIFEST.md), [wattbot/backbone_protocol.py](../../../wattbot/backbone_protocol.py), [wattbot/paperqa_sources.py](../../../wattbot/paperqa_sources.py), and [wattbot/upstream_mechanisms.py](../../../wattbot/upstream_mechanisms.py). TAT-QA helper `tag_op/tagop/modeling_tagop.py::get_continuous_tag_slots` and FinQA helper `code/utils/general_utils.py::table_row_to_text` are checked against exact file hashes, then only selected pure functions are extracted with AST. Their learned models and retrievers are not used.

### Additional source-only copies

The user-owned directory `/mmlab_students/storageStudents/nguyenvd/utrg-tribc/ref_repos` **currently exists**, contrary to the older Step 1 report's absence claim. The following entries have no own `.git`; their exact remote/commit and frozen provenance are **UNVERIFIED**. Their names alone must not establish upstream identity, revision or runtime use. They were not modified or executed:

- `/mmlab_students/storageStudents/nguyenvd/utrg-tribc/ref_repos/CRAG-in-KDD-Cup2024` — source-only/unversioned directory; no independent Git metadata verified.
- `/mmlab_students/storageStudents/nguyenvd/utrg-tribc/ref_repos/KohakuRAG` — source-only/unversioned directory; no independent Git metadata verified.
- `/mmlab_students/storageStudents/nguyenvd/utrg-tribc/ref_repos/MinerU` — source-only/unversioned directory; no independent Git metadata verified.
- `/mmlab_students/storageStudents/nguyenvd/utrg-tribc/ref_repos/OpenScholar` — source-only/unversioned directory; no independent Git metadata verified.
- `/mmlab_students/storageStudents/nguyenvd/utrg-tribc/ref_repos/WAG_BOT` — source-only/unversioned directory; no independent Git metadata verified.
- `/mmlab_students/storageStudents/nguyenvd/utrg-tribc/ref_repos/docling` — source-only/unversioned directory; no independent Git metadata verified.
- `/mmlab_students/storageStudents/nguyenvd/utrg-tribc/ref_repos/paper-qa` — source-only/unversioned directory; no independent Git metadata verified.
- `/mmlab_students/storageStudents/nguyenvd/utrg-tribc/ref_repos/pymupdf4llm` — source-only/unversioned directory; no independent Git metadata verified.
- `/mmlab_students/storageStudents/nguyenvd/utrg-tribc/ref_repos/wattbot-2026` — source-only/unversioned directory; no independent Git metadata verified.

Existing `/mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026/outputs/research/source_snapshots/paperqa` and `/mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026/outputs/research/source_snapshots/openscholar` are preserved unversioned snapshots. The Step 1 manifest warns that the latter is not verified as the AkariAsai implementation. Prefer the verified Git sources above. No `repo_ref` sibling exists. No other users' private directories or credentials were searched.

PDF integrations on the canonical path are local installed `pypdf`/PyMuPDF and WattBot table/corpus modules, not an assumed Docling/MinerU runtime. The existence of their source-only copies above does not establish integration. See [wattbot/kohaku_live.py](../../../wattbot/kohaku_live.py), [wattbot/corpus.py](../../../wattbot/corpus.py), [wattbot/pdf_tables.py](../../../wattbot/pdf_tables.py), and [wattbot/table_geometry.py](../../../wattbot/table_geometry.py).

## 3. Corpus, native index, embedding and provenance

| Resource | Absolute location | Verified identity / meaning |
| --- | --- | --- |
| Canonical native SQLite index; immutable-mode schema read only | `/mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026/outputs/research/backbone_duel_20261114/kohaku_index/native.db` | SHA-256 `3ce039bb8c166f3aa5c306135197d10b2b5dd277b651976801b20ff3e54edc14`; 458,162,176 bytes |
| Native ingestion manifest; per-document receipts also exist in documents/ | `/mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026/outputs/research/backbone_duel_20261114/kohaku_index/manifest.json` | SHA-256 `33b17c7e0e8c75550b83f855e3d6ca671eae12729f1d012be0dfa67044aa180f`; 14,342 bytes |
| Corpus document identities/source SHA-256 values and parse status | `/mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026/data/processed/parse_manifest.json` | SHA-256 `34ef612128be4334b1249eaefc77eefb4318af61c007de24c81b58e295514c32`; 44,936 bytes |
| Structured source chunks used by Corpus; not a replacement recovery index | `/mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026/indexes/bm25/chunks.jsonl` | SHA-256 `190cc354f42ae1cdc2513cda82b660df311723ba0c92b3392883c1d91ca98f1d`; 15,772,455 bytes |
| Fingerprint binding for preserved structured chunks | `/mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026/indexes/bm25/manifest.json` | SHA-256 `bacfc7c808bd5654dcc0c2253faa047d6a9f62d39c58d570b7ea36265b4514de`; 556 bytes |

- Source PDFs: `/mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026/data/papers`; 122 `*.pdf` files counted. This inventory did not rehash/read all PDFs or claim a new corpus-wide integrity certification. The earlier experiment validated its actual touched PDFs; hashes are in saved receipts.
- The native manifest reports 122 documents and pinned Kohaku revision. `KVaultNodeStore` in `/mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026/references/upstream/kohakurag/src/kohakurag/datastore.py` uses KohakuVault metadata plus sqlite-vec vectors in one SQLite file. Immutable schema inspection found `kohakuvault_meta`, `rag_nodes_kv`, `rag_nodes_vec*`, `rag_nodes_para_full_vec*`, `rag_nodes_images_vec*` and `rag_nodes_bm25*`. Presence of BM25 tables does not mean canonical retrieval uses BM25; configured append is zero. Canonical dimensions are 1024 (manifest/native adapter), paragraph mode averaged.
- `Corpus.load(root)` reads the parse manifest and structured chunks, validates chunks against the BM25 manifest fingerprint, and exposes `documents`, `pages`, and source hashes. It is read-only; it does not build the native retrieval index.
- Metadata URL lookup for final citations: `/mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026/data/raw/metadata.csv` (located from code; contents not needed/read here). Original labels, locked/frozen evaluation manifests and historical prediction/ledger contents are not inventory inputs.
- Native immutable files must not be opened directly through a mutating native constructor: KVault enables auto-pack. `canonical_run` copies native.db into a temporary working directory; `recover_gap_queries` independently copies it, checks before/after original hashes and rejects nonempty WAL. Immutable SQLite inspection here used `mode=ro&immutable=1`, not KVault construction.
- Local embedder: `jinaai/jina-embeddings-v3`, revision `ab036b023d30b4d1138c4c3bfa9f0c445ab455d6`. Verified snapshot directory: `/mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026/data/phase2/models/hub/models--jinaai--jina-embeddings-v3/snapshots/ab036b023d30b4d1138c4c3bfa9f0c445ab455d6`.
- Preserved cache directories exist: `/mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026/data/phase2/models/hf_native/hub` and `/mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026/data/phase2/models/hf_native/modules`. `configure_native_environment(root)` enables HF/Transformers offline modes, disables CUDA and telemetry, and uses these caches. `native_embedder(root, reference)` resolves the historical snapshot receipt via `common.workspace_path`, loads the local Jina model on CPU, and fixes encode batch size to 8. No weight file was copied, downloaded, loaded or hashed in this inventory.
- The historical Jina receipt contains a migration-era path string. `common.workspace_path` maps authenticated old workspace-relative locations to this actual Linux workspace without rewriting the receipt; only the resolved Linux location above is the execution path.

## 4. Canonical production → proof → verifier call graph

The following is the actual active source-bound path; the generic `wattbot.verification.verify` is a different proof schema and is **not** the final verifier called by this branch.

```text
submission_run.canonical_run (temporary native DB; run authorization; injected adapters)
  -> SubmissionKohakuWattBot.answer [inherits KohakuWattBot.answer]
     -> optional plan_question_requirements (question-only; before retrieval)
     -> kohaku_live.pipeline -> upstream RAGPipeline / native KVault store / local Jina
     -> kohaku_live.answer -> RAGPipeline.run_qa
          -> LLMQueryPlanner.plan (normal native path; model-backed)
          -> RAGPipeline.retrieve (dense search, dedup, frequency rerank, hierarchy expansion)
          -> native answer generation and native response parsing
     -> optional assess_semantic_evidence -> canonical_kohaku_evidence -> EvidenceChainAssembler
     -> optional recover_evidence_gaps -> controller -> retrieval/page adapter -> reassessment
          [serialized diagnostics only; does NOT replace native evidence]
     -> SubmissionKohakuWattBot.refine_native -> KohakuWattBot.refine_native
          -> scientific.native_packets(native, corpus)
          -> source_selection.source_prompt / SPAN_SYSTEM [all canonical profiles]
          -> optional ordering wrapper; optional diagnostic prompt wrapper
          -> scientific.refine -> ProofCompletion / SubmissionProofCompletion
          -> llm_io.json_object -> evaluate_source_bound -> scientific.evaluate_proof
          -> optional verify_operand_bindings [candidate]
          -> preserve_categorical_scope
     -> answer_serialization.serialize_answer
     -> attach nonauthoritative Step 1/2/3 receipts and native evidence/cost receipts
  -> submission_csv.prediction_row / material_sources -> checkpoint -> export validation
```

`KohakuWattBot.answer` is serialized by `_answer_lock`. `kohaku_live.pipeline` configures top_k 16, three native planned queries, retrieval deduplication, frequency rerank, parent depth 1, child depth 0, snippet dedup none, BM25 append 0. **The normal native answer path includes model calls**; do not invoke it as an offline retrieval probe. Step 3 uses the separate deterministic-planner retrieval-only adapter.

### Exact signatures and source entry points

Signatures below were parsed from current source, not reconstructed from reports. `root` means the verified absolute workspace above; linked files resolve to the real source.

| Source | Signature | Contract / role |
| --- | --- | --- |
| [wattbot/kohaku_production.py:501](../../../wattbot/kohaku_production.py#L501) | `async KohakuWattBot.answer(self, question, *, question_metadata=None, question_requirements=None)` | Question and optional question-only metadata/contract -> final result dict |
| [wattbot/kohaku_production.py:195](../../../wattbot/kohaku_production.py#L195) | `async KohakuWattBot.refine_native(self, question, native, *, complete=None)` | native record + injectable completion -> (proof result, completion calls) |
| [wattbot/kohaku_live.py:177](../../../wattbot/kohaku_live.py#L177) | `pipeline(root, reference, index, budget, limits, question_id)` | Construct native pipeline; no offline safety implied |
| [wattbot/kohaku_live.py:204](../../../wattbot/kohaku_live.py#L204) | `async answer(module, pipeline, question, *, task_contract='')` | Native run_qa -> native submission and exact snippet evidence dicts |
| [wattbot/scientific.py:335](../../../wattbot/scientific.py#L335) | `native_packets(record, corpus, *, structured_pages=False, pdf_tables=False)` | Native evidence -> legacy proof EvidencePacket list |
| [wattbot/source_selection.py:89](../../../wattbot/source_selection.py#L89) | `source_prompt(root, question, packets, issues=())` | Original packets + question/issues -> JSON user prompt |
| [wattbot/scientific.py:310](../../../wattbot/scientific.py#L310) | `proof_prompt(question, packets, issues=())` | Original line-numbered sources/table context -> JSON string |
| [wattbot/scientific_run.py:93](../../../wattbot/scientific_run.py#L93) | `ProofCompletion.__call__(self, system, prompt)` | System/user strings -> content/response_id; journal replay or budgeted dispatch |
| [wattbot/submission_run.py:41](../../../wattbot/submission_run.py#L41) | `SubmissionProofCompletion.__call__(self, system, prompt)` | Bounds response recovery_queries to two without rewriting provider receipts |
| [wattbot/scientific.py:363](../../../wattbot/scientific.py#L363) | `refine(question, native, packets, complete, *, recover=None, max_attempts=2, system=None, prompt_builder=proof_prompt, proof_evaluator=evaluate_proof, recover_proof=None, reject_native_fallback=False)` | Bounded proof loop with injectable builders/evaluators/recovery |
| [wattbot/source_selection.py:131](../../../wattbot/source_selection.py#L131) | `evaluate_source_bound(root, raw, question, packets)` | Raw proof -> coordinate-normalized source-verified proof or insufficiency |
| [wattbot/scientific.py:80](../../../wattbot/scientific.py#L80) | `fact_value(raw, packet)` | Fact + exact packet -> typed value and original source/cell receipt |
| [wattbot/scientific.py:197](../../../wattbot/scientific.py#L197) | `evaluate_proof(raw, question, packets)` | Raw facts/expression -> deterministic checked proof result or None |
| [wattbot/operand_verification.py:121](../../../wattbot/operand_verification.py#L121) | `verify_operand_bindings(question, proof, packets)` | Additional source entity/unit/header/scope check for candidate numeric proofs |
| [wattbot/answer_serialization.py:24](../../../wattbot/answer_serialization.py#L24) | `serialize_answer(question, result)` | Task-specific lossless answer formatting |
| [wattbot/submission_csv.py:111](../../../wattbot/submission_csv.py#L111) | `prediction_row(original, record, metadata, source_hashes)` | Final source-backed row with pinned source URLs/materials |
| [wattbot/kohaku_production.py:313](../../../wattbot/kohaku_production.py#L313) | `async KohakuWattBot.assess_semantic_evidence(self, question, native, requirements)` | Step 2 typed coverage; retains last_kohaku_evidence |
| [wattbot/kohaku_production.py:365](../../../wattbot/kohaku_production.py#L365) | `async KohakuWattBot.recover_evidence_gaps(self, question, requirements, native, coverage)` | Step 3 typed runtime report serialized as dict |
| [wattbot/question_requirements.py:545](../../../wattbot/question_requirements.py#L545) | `QuestionRequirementPlanner.plan(self, question: Question, metadata: Mapping[str, Any] \| None=None)` | Injected question-only completion -> validated requirements or unresolved fallback |
| [wattbot/evidence_chains.py:958](../../../wattbot/evidence_chains.py#L958) | `EvidenceChainAssembler.assemble(self, question: Question, requirements: QuestionRequirementContract \| None, evidence: Sequence[KohakuEvidence])` | Question+requirements+KohakuEvidence -> typed coverage |
| [wattbot/evidence_gap_recovery.py:823](../../../wattbot/evidence_gap_recovery.py#L823) | `async EvidenceGapRecoveryController.run(self, question, requirements, initial_evidence, *, retriever, local_recoverer=None, retrieval_observation=None, initial_coverage=None)` | Bounded source recovery -> typed report |
| [wattbot/kohaku_recovery.py:331](../../../wattbot/kohaku_recovery.py#L331) | `async recover_gap_queries(pipeline, question, corpus, queries, *, index_db, reference)` | Retrieval-only canonical adapter -> typed RecoveryBatch |

### Evidence conversion, proof schema, immutable checks and limits

- Original native evidence first enters the proof head at `refine_native -> native_packets(native, corpus)`. It is a list of native `{doc_id,node_id,text,page,metadata}` snippets, not Step 2 chain summaries. `native_packets` deduplicates by text/document/page fingerprint and uses `kohaku:` IDs. Step 2 conversion instead deduplicates by original node identity and preserves distinct same-text nodes. **Do not assume one-to-one cardinality between Step 2 packets and proof packets.** STEP 04 must reconcile IDs and retain exact original text, line numbers and source anchors.
- `proof_prompt` uses `original_sources` with id/document/page/source_kind and inclusive one-based text lines, plus table/header/footnote metadata where available. `source_prompt` appends existing `planning.analyze()` navigation requirements and pure FinQA row navigation. This existing legacy plan is distinct from the Step 1 typed semantic contract. Navigation text is not quoted evidence.
- `scientific.SYSTEM` / `source_selection.SPAN_SYSTEM` request one JSON object: status, answer_type, bounded facts (1–16), expression, optional support_facts and explanation. Facts use known evidence IDs, source lines, exact text or numeric value+unit, scope rationale and optional original table cell/unit lines. Model output does not get to select arbitrary citations or insert constant arithmetic leaves.
- `scientific.refine` parses `response['content']` through strict `llm_io.json_object`; max_attempts is 1 or 2, canonical setting 2. The active source-span branch uses `evaluate_source_bound` (not `evaluate_selection`). A separate opt-in evidence-complete branch exists but is false in all canonical profiles.
- `evaluate_source_bound` allows only a unique whitespace-matched original substring to locate corrected lines, or Boolean `quote_lines` copying. Unknown IDs, absent/ambiguous source quotes, invented coordinates and malformed schema reject. `evaluate_proof -> fact_value` checks line spans, number transcription, compatible units/magnitude, source cells/headers, dimensional arithmetic with Decimal and bounded expressions. Categorical output selects exact source terms; Boolean verdict requires source assertion and explicit rationale. General semantic scope/entailment is still model assessed, not guaranteed by successful numerical/anchor validation.
- `refs` are sorted document IDs derived from actually used expression/support facts. `SubmissionAnswer` retains question ID and supplied answer unit; `prediction_row` validates metadata citation IDs, source hash/quote spans, pinned URLs and final formatting. `material_sources` checks facts against original packet substrings; answered refs need original material. Legacy/fallback outputs may source materials from a whole native packet rather than proof facts. This fidelity behavior must be understood, not silently expanded into an entailment claim.
- Candidate enables `verify_operand_bindings`; failure cannot silently accept the native result because `reject_native_fallback=True`. A bounded source-proof failure raises `EvidenceError`; `canonical_run` converts only an error carrying proof attempts and native control to an explicit `is_blank` abstention checkpoint. Technical/transport failures otherwise propagate; they are not normal evidence insufficiency.
- Other profiles can return `unverified_native_fallback` after proof exhaustion. `preserve_categorical_scope` may separately return a source-supported native categorical term and label the fallback semantically unverified. STEP 04 must preserve these current policies when disabled and explicitly specify any opt-in change; do not describe the current baseline as universally proof-only.
- `ProofCompletion` allows at most two calls, serializes temperature 0 / JSON response format / max tokens and validates each request through limits. Journal replay requires exact request hash and saved response integrity; uncertain entries block retries. `SubmissionProofCompletion` caps recovery queries only. `WaferLimit.request` pins provider `only=['wafer']`; `RunBudget.call` enforces limits, decoding, per-stage physical calls, campaign liabilities and route. **Do not instantiate budget/run objects during context collection**: constructors may write journals.
- Native stage uses max output 4096; proof stage 8192. Canonical request ceiling is 512,000 bytes, context 1,048,576 tokens, deadline 120 seconds. These are existing config values, not new spending authorization. The current inventory does not audit current account credit or authorize any dispatch.

## 5. STEP 01–03 public contracts, actual status and trust boundaries

| Stage | Verified code / API | Actual handoff status |
| --- | --- | --- |
| 01 | `QuestionRequirementPlanner(complete, model_name=None).plan(question, metadata=None)`; `parse_requirement_response`; `unresolved_requirements`; `KohakuWattBot.plan_question_requirements` | IMPLEMENTED — SEMANTIC RUNTIME PENDING. Schema/fixture validation is not demonstrated real model question understanding. |
| 02 | `canonical_kohaku_evidence(record, corpus)`; `EvidenceChainAssembler(semantic_assessor=None, ...)`; `assemble`; `serialize_coverage_diagnostics`; `unassessed_coverage` | PASS — SOURCE-GROUNDED ASSEMBLY VERIFIED; MODEL SEMANTICS PENDING (limited explicit textual rules; semantic assessor integration is fixture-tested). |
| 03 | `EvidenceGapRecoveryController.decide/run`; `recover_gap_queries`; `KohakuWattBot.recover_evidence_gaps`; diagnostic `evidence_gap_recovery` result field | PARTIAL — REQUIRED RECOVERY BEHAVIOR MISSING. Real index works; authentic new-source experiment did not improve supported requirement coverage. |

### Step 1 contract

[wattbot/question_requirements.py](../../../wattbot/question_requirements.py) declares `QuestionRequirementContract`, `RequirementTarget`, `RequirementEntity`, `FactRequirement`, `RelationRequirement`, `NumericRequirement`, `OperationRequirement`, `ComparisonRequirement`, `ScopeRequirement`, `TableRequirement`, `SourceRoleRequirement` and `RequirementDependency`. Contract includes question+unit hash, schema version, target, entity/study/benchmark/model/measurement roles and identity states, directed edges, numerical roles/units/dimensions/operations, scope, source roles, dependencies, uncertainty, runtime status and optional response hashes. It contains no source support or answer values. Exact mentions, aliases, ambiguous and unresolved identities remain distinct; no entity alias should be upgraded by retrieval rank.

`RequirementCompletion.__call__(system,prompt)` is injected. There is no default paid or offline generative runtime. Missing backend/invalid output leads to an explicit unresolved fallback. Contract `runtime_status='model_response'` in an injected test is a schema state, not proof that a real semantic model ran. No model request may be added merely to enable Step 1 during STEP 04.

### Original source contract and Step 2 assessment

[wattbot/contracts.py](../../../wattbot/contracts.py) `EvidencePacket` fields: id, doc_id, chunk_id, page, source_sha256, text, spans, section_path, bboxes, caption, modality, slots, source_kind, table, quantities, qualifiers, image_path, fidelity. `SourceSpan` stores start/end/text; offsets refer to the packet's exact Unicode text, not fabricated PDF-global coordinates.

[wattbot/evidence_chains.py](../../../wattbot/evidence_chains.py) public structures:

- `KohakuEvidence(packet,hierarchy,retrieval_rank,source_identity_verified,context_role)` wraps the original packet.
- `SourceHierarchy` preserves only supplied document/section/paragraph/sentence, parent/child and paragraph character fields. Missing hierarchy is not synthesized.
- `SourceAnchor` binds evidence/node/document/hash/page/source kind, exact quote, start/end/coordinate_space, section path, bboxes, hierarchy, role and optional table context.
- `RequirementEvidence`: requirement ID/type, assessment, processing outcome, support_state, source_context_state, separate support/candidate/contradiction anchors, missing links, alternatives and reason.
- `EvidenceChain`: terminal/ordered requirement IDs, directed edges, bridge entities, aggregate assessment/outcome/support state and anchors.
- `EvidenceCoverageDiagnostics`: question hash, requirement runtime, counts, retained hierarchy/dedup diagnostics, character count, requirement rows/chains, reasons, semantic runtime and route.

Evidence assessment: `UNASSESSED`, `CANDIDATE`, `SUPPORTED`, `CONTRADICTED`, `UNRESOLVED`. Independent `ProcessingOutcome`: `SUCCESS`, `MODEL_UNAVAILABLE`, `EXTRACTION_FAILED`, `SOURCE_ANCHOR_INVALID`, `ASSESSMENT_TIMEOUT`, `SERIALIZATION_FAILED`, `CONTEXT_TRUNCATED`, `INVALID_REQUIREMENTS`, `REQUIREMENTS_UNAVAILABLE`, `ASSESSMENT_FAILED`. Support states: `candidate`, `explicit_textual_support`, `verified_grounded_derivation`, `unresolved`, `contradicted`. A `SUPPORTED` label alone must not override its processing outcome or source anchors.

The assembler checks bounded packets/source identity/spans and a narrow set of directed exact-endpoint predicate frames, compatible measurement units, scope/table integrity and dependency completeness. Co-location or matching numbers are not support. Contradiction anchors and alternatives are retained. Maximum assembly input: 256 packets / 240,000 characters; assessor request cap 96,000 bytes; diagnostic cap 256,000 bytes; 48 anchors per requirement per class. Saturation/serialization errors invalidate assessments instead of truncating truth-bearing context.

`SemanticRelationAssessor.assess(request)` is injected only. `_validate_semantic_response` checks schema, requirement ID/direction, supplied evidence IDs and exact quoted offsets. It permits **multiple anchors** and requires both directed endpoint mentions somewhere in the concatenated anchored text; it does **not** require each individual quote to name both endpoints. Valid anchors are necessary, not an independent semantic entailment proof. General paraphrase/alias/table reasoning depends on the assessor, whose real model runtime is pending. A source-valid hallucinated relationship is not automatically disproved by quote validation alone; STEP 04 needs an explicit semantic-trust policy, not broader anchor acceptance.

### Step 3 report and routing

[wattbot/evidence_gap_recovery.py](../../../wattbot/evidence_gap_recovery.py) declares `RecoveryLimits`, `RecoveryTarget`, `RecoveryQuery`, `RequirementRecoveryDecision`, `RecoveryDecision`, `RecoveryBatch`, `CoverageProgress`, `RecoveryRoundTrace`, `EvidenceGapRecoveryReport`, `GapOrigin`, `RecoveryChannel` and `RecoveryExecutionStatus`.

Routing `Step3Route`: `RECOVERABLE_EVIDENCE_GAP`, `SEMANTIC_INTERPRETATION_PENDING`, `CONTRADICTORY_EVIDENCE`, `TECHNICAL_FAILURE`, `NO_RECOVERY_NEEDED`. Per-requirement routing is authoritative for recovery eligibility, not just a global route. Gaps, present-but-unresolved relations, and technical failures are independent dimensions. Contradictions are preserved, not searched away. Missing runtime does not itself authorize another search. No route independently accepts a final answer.

Recovery execution statuses: SUCCESS; RETRIEVAL_ADAPTER_UNAVAILABLE; RETRIEVAL_TIMEOUT; RETRIEVAL_FAILED; SOURCE_DOCUMENT_UNAVAILABLE; SOURCE_HASH_MISMATCH; SOURCE_PAGE_INVALID; SOURCE_ANCHOR_INVALID; INVALID_REQUIREMENTS; RETRIEVAL_CONFIG_INVALID; EVIDENCE_EXTRACTION_FAILED; EVIDENCE_MERGE_FAILED; CONTEXT_BUDGET_EXHAUSTED; BUDGET_EXHAUSTED; QUERY_CYCLE; NO_PROGRESS; SERIALIZATION_FAILED.

Default bounds: 2 rounds, 2 queries/round, 4 total queries, 4 counted dense retrieval operations, 24 additional unique nodes, 48,000 additional characters, 256 total packets, 240,000 total characters, 2 local page lookups, 24 hierarchy nodes, 60 seconds per awaited retrieval, 512,000 report bytes. Dense fan-out and local lookups are separate counters. Candidate context additions are separately reported and do not alone count as meaningful source/semantic progress.

The report separates initial IDs, recovered IDs/packets, initial/final coverage, round queries/decisions/provenance, rejected nodes, operations/count completeness, source versus semantic progress, execution status and stop reason. Controller returns a typed `EvidenceGapRecoveryReport`; **the canonical `recover_evidence_gaps` wrapper returns `report.as_dict()`**, not the typed object. STEP 04 must explicitly decide to retain a typed report locally or strictly validate that dictionary; the existing handoff loosely describes it as typed.

Final authentic experiment: all 12 saved initial nodes retained, one generated query, 9 validated new nodes, 21 final packets / 22,102 characters, fact UNRESOLVED → UNRESOLVED, zero source/semantic support progress, stop NO_COVERAGE_PROGRESS. Generic non-numeric fact matching does not bind retrieved trained-on prose to the open-ended training-dataset attribute; the original question also leaves model/study instance ambiguous. This is not repaired by prompt ordering or operation accounting.

Subsequent minimal accounting correction now aggregates index-batch hierarchy reads before failure checks and rejects successful over-budget batches before merge. Historical 12 adapter / 0 controller receipt is preserved. Budget enforcement is **returned-batch acceptance and continuation**, not preemption of reads already performed inside an awaited adapter call.

Evidence: [outputs/research/semantic_evidence_program/step1/QUESTION_REQUIREMENT_CONTRACT.md](../../../outputs/research/semantic_evidence_program/step1/QUESTION_REQUIREMENT_CONTRACT.md), [outputs/research/semantic_evidence_program/step1/SEMANTIC_PLANNER_IMPLEMENTATION.md](../../../outputs/research/semantic_evidence_program/step1/SEMANTIC_PLANNER_IMPLEMENTATION.md), [outputs/research/semantic_evidence_program/step2/SOURCE_GROUNDED_CHAIN_DESIGN.md](../../../outputs/research/semantic_evidence_program/step2/SOURCE_GROUNDED_CHAIN_DESIGN.md), [outputs/research/semantic_evidence_program/step2/STAGE_02_ACCEPTANCE.md](../../../outputs/research/semantic_evidence_program/step2/STAGE_02_ACCEPTANCE.md), [outputs/research/semantic_evidence_program/step3/SESSION_HANDOFF.md](../../../outputs/research/semantic_evidence_program/step3/SESSION_HANDOFF.md), [outputs/research/semantic_evidence_program/step3/STAGE_03_ACCEPTANCE.md](../../../outputs/research/semantic_evidence_program/step3/STAGE_03_ACCEPTANCE.md), [outputs/research/semantic_evidence_program/step3/HIERARCHY_ACCOUNTING_CORRECTION.md](../../../outputs/research/semantic_evidence_program/step3/HIERARCHY_ACCOUNTING_CORRECTION.md).

## 6. Canonical configurations and feature defaults

Exact paths: `/mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026/configs/inference/baseline.json`, `/mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026/configs/inference/control.json`, `/mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026/configs/inference/candidate.json`. These are validated by `submission_run.canonical_profile`; `canonical_prepare` overlays `features` into a run policy and copies top-level feature gates explicitly. `KohakuWattBot` consumes flattened run policy fields, not the nested config directly. All profiles use native Kohaku + source-bound scientific head, DeepSeek `deepseek/deepseek-v4.1-flash-1017`, serving provider Wafer through OpenRouter, temperature 0, reasoning disabled; no settings were changed or dispatched.

| Flag | baseline | control | candidate |
| --- | --- | --- | --- |
| evidence_ordering | false | false | false |
| question_requirement_planning | false | false | false |
| semantic_evidence_chains_enabled | false | false | false |
| evidence_gap_recovery_enabled | false | false | false |
| controlled_experiment | false | true | true |
| source_span_selection | true | true | true |
| evidence_complete_selection | false | false | false |
| question_page_recovery | false | true | true |
| operand_query_fallback | false | true | true |
| scope_operand_selection | false | false | false |
| source_operand_verification | false | false | true |
| table_geometry_adapter | false | false | true |

Feature dependencies are strict Booleans. Chains require a controlled profile; recovery requires controlled + question planning + chains. It does not silently enable them. Ordering is independent. Operand verification requires source-span selection, operand fallback and controlled profile, with scope selection false; table geometry additionally requires operand verification. Page recovery requires the scientific source-selection head. None is a STEP 04 flag: **no STEP 04 proof-chain integration flag or behavior currently exists**.

Existing OFF controls: the planner, chain assembler and recovery hook are bypassed by their flags. Tests assert unchanged system/user proof strings or captured native proof evidence and identical submissions under diagnostic-only ON/OFF. These do not prove a future STEP 04 OFF path before implementation; a new independent opt-in gate and explicit request-byte/input/output equivalence tests are required by the future specification. Hash/journal compatibility rules mean even benign source/prompt changes can invalidate historical replay; new source snapshots must not overwrite old protocols.

## 7. Tests, saved receipts and reusable offline fixtures

**Not executed in this inventory.** The latest saved receipt [outputs/research/semantic_evidence_program/step3/test_receipts/hierarchy_accounting_correction.json](../../../outputs/research/semantic_evidence_program/step3/test_receipts/hierarchy_accounting_correction.json) records **665 collected / 659 passed / 6 skipped / 0 failed**, 3 existing pandas warnings, and **157 focused passes**. The six skips are two optional litellm cases and four PaperQA cases. Step 1 reports 600/594/6/0 and 33 new planner cases; Step 2 reports 628/622/6/0. Fixture passes do not establish real semantic inference or fresh answer accuracy.

| Files | Reusable coverage / boundary |
| --- | --- |
| [tests/test_question_requirements.py](../../../tests/test_question_requirements.py) | Question-only structured response fixtures, ambiguity, counterfactual roles/scopes/units, invalid graphs/schema, missing runtime, OFF/ON pre-retrieval integration |
| [tests/test_evidence_chains.py](../../../tests/test_evidence_chains.py) | Exact anchors, supported multi-document explicit chain; wrong entity/study/benchmark, same values, reversed direction, units, table headers, hierarchy loss, bounded serialization; injected assessor responses and forged quotes; canonical diagnostic ON/OFF proof equivalence |
| [tests/test_evidence_gap_recovery.py](../../../tests/test_evidence_gap_recovery.py) | Recovery eligibility, mixed pending/gap, false candidate progress, technical failures, canonical diagnostic-only ON/OFF, wrong header/page, operation bounds; six hierarchy accounting regression cases using a saved real adapter receipt shape |
| [tests/test_kohaku_production.py](../../../tests/test_kohaku_production.py) and [tests/test_canonical_inference.py](../../../tests/test_canonical_inference.py) | Head selection, one shared class, canonical profile rules, checkpoint corruption/resume, source-rejection abstention, transport and scope controls |
| [tests/test_scientific.py](../../../tests/test_scientific.py), [tests/test_source_selection.py](../../../tests/test_source_selection.py), [tests/test_evidence_selection.py](../../../tests/test_evidence_selection.py) | Proof parsing, scientific numbers/units, exact source span/citation and Boolean lines, row navigation vs original evidence, native fallback |
| [tests/test_operand_verification.py](../../../tests/test_operand_verification.py), [tests/test_operand_followup.py](../../../tests/test_operand_followup.py) | Candidate guard, scope/entity binding and invalid numeric fallback; bounded followup/recovery request wiring |
| [tests/test_pdf_tables.py](../../../tests/test_pdf_tables.py), [tests/test_table_geometry.py](../../../tests/test_table_geometry.py), [tests/test_table_structure_gate.py](../../../tests/test_table_structure_gate.py) | Faithful row/column/header/cell/footnote identity, invalid geometry/flat grids, units and q222-style source calculations |
| [tests/test_evidence_wiring.py](../../../tests/test_evidence_wiring.py), [tests/test_question_page_recovery.py](../../../tests/test_question_page_recovery.py) | Retained vs recovered source wiring, actual prompt budget, late document/pages, deterministic callback fixtures |
| [tests/test_evidence_ordering.py](../../../tests/test_evidence_ordering.py), [tests/test_answer_serialization.py](../../../tests/test_answer_serialization.py), [tests/test_scientific_policy.py](../../../tests/test_scientific_policy.py) | Packet-preserving order, disabled identity behavior, scoped categorical term and final task formatting |
| [tests/test_llm_io.py](../../../tests/test_llm_io.py), [tests/test_api_budget.py](../../../tests/test_api_budget.py), [tests/test_campaign_budget.py](../../../tests/test_campaign_budget.py), [tests/test_campaign_amendments.py](../../../tests/test_campaign_amendments.py), [tests/test_submission.py](../../../tests/test_submission.py) | Strict JSON, fake transports, durable receipts/unknown liabilities, authorization, request budgets, source-backed export and checkpoint policies |

Safe reusable saved sources (read-only; exposed/synthetic, never independent hidden validation):

- `/mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026/outputs/research/semantic_evidence_program/step2/test_receipts`: saved explicit-source relation and q243 native evidence-chain diagnostic. q243 remains semantic-pending/ambiguous, not solved.
- `/mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026/outputs/research/semantic_evidence_program/step3/test_receipts/final_missing_source_experiment`: executable zero-network script, before/after exact original/recovered packets, manual question-only contract, negative control and summary. It is an unresolved real-retrieval case, not a positive recovery example.
- `/mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026/outputs/research/semantic_evidence_program/step3/test_receipts/real_kohaku_relation_queries.json` and `real_kohaku_saved_node_assembly.json`: actual returned sources + explicit source reassembly/counterfactual; not a genuine recovered bridge before/after pass.
- `/mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026/outputs/research/semantic_evidence_program/step3/test_receipts/deterministic_bridge_fixture.json`: injected-retriever positive controller fixture only.
- `/mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026/outputs/research/semantic_evidence_program/step3/test_receipts/canonical_page_context_q222_geometry.json`: actual read-only page/table context receipt. Page-only recovery is not proof of native index missing-bridge recovery.
- `/mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026/outputs/research/e2e_evidence_wiring_fix/q243_replayed_prompt.json`: saved prompt fixture used by the current test; not fresh end-to-end inference. Historical exact request hashes/serialized messages must remain unmodified.

## 8. Protected/frozen interfaces and operations

- Do not edit original PDFs, parse/source manifests, immutable native index, original structured indexes, protected development/validation labels, official Score.py, historical predictions/checkpoints/submissions, source snapshots, budget journals or timeout liabilities. Source provenance and original coordinate space are not negotiable.
- Do not call `canonical_run`, `canonical_preflight`, budget constructors, `run_qa`, provider clients, embedding downloads or corpus preparation while doing context collection. Several orchestration functions perform network checks or write receipts even when named preflight/dry-run. None was executed here.
- No package/env changes, model or dataset downloads, reindex, full317, Kaggle submit, source/PDF mutation, reset/clean/commit/push, paid inference or provider requests are authorized. Old paid approvals do not authorize a new semantic stage.
- Do not access protected answer files to devise requirements, query hints or prompts. Existing exposed answer expectations belong only in an authorized evaluation layer.
- Preserve both the source-bound scientific verifier and candidate operand guard. Candidate/contradictory/unresolved rows, technical failures, source-valid but semantically unverified aliases, or missing runtime cannot be serialized as supported facts.

## 9. Missing information, discrepancies and decisions for the final STEP 04 specification

1. **No verified semantic runtime.** Planner/assessor backend choice and authorization are unresolved; do not interpret the existing Jina retriever as an entailment model. Any extra completion needs separate explicit request and cost authorization. A source-anchored prompt can be built offline without claiming general semantic judgments.
2. **STEP 03 remains PARTIAL.** Missing source material was retrieved in the authentic experiment but the typed fact stayed unresolved. A literal generic fact matcher misses trained-on paraphrases, and multiple model/study instances remain possible. STEP 04 must not repair this by promoting a candidate or silently weakening identity checks.
3. **Stale handoff:** `step3/STEP4_INTERFACE_AND_READINESS.md` still says native retrieval is blocked by absent KohakuVault. Actual dependency and native retrieval receipts supersede that sentence; do not carry it into the new specification. Its claim that the canonical wrapper returns the typed report is also imprecise: it serializes a dict.
4. **Stale Step 1 reference inventory:** a sibling `ref_repos` directory now exists, but those source copies lack independent Git provenance. Their observed names cannot replace the pinned active checkout.
5. **Packet identity vs legacy dedup:** Step 2 native node-preserving conversion and proof packet text-fingerprint conversion differ. Stable source IDs, exact source text and quotes must be reconciled before a chain can point into the actual proof packet set. Character offsets cannot simply be treated as original line intervals or PDF-global coordinates.
6. **Anchor validation is not entailment.** Existing semantic response schema supports multiple anchored quotes and endpoint union but does not independently establish entity coreference or scientific relation semantics. Specify what is navigation, what is a supported claim, and what must remain pending.
7. **Current diagnostic failure must not alter answers.** The existing no-change OFF policy and technical fallback are tested; no STEP 04 gate exists. Future dependency rules, malformed-context fallback, contradiction rendering and serialization limits need explicit acceptance tests before any activation.
8. **Budget boundary:** fixed model/decoding/request counts and prior request hashes are frozen. Appending chain context changes request bytes, replay compatibility and estimated costs. No existing authorization implies permission for additional calls or enlarged limits. Hierarchy budgets are enforced after a batch returns, not as an in-flight hard ceiling.
9. **Historical safety classification:** code and recorded tests establish explicit failure/abstention behaviors, not broad semantic correctness. The current categorical/Boolean proof uses model-assessed semantic rationale. Do not claim the existing verifier proves general entailment.

## 10. Recommended smallest STEP 04 integration boundary (design only)

1. Add a new **independent, OFF-by-default opt-in** in the final specification; do not reuse evidence ordering, chain assessment or recovery flags. Extend canonical profile validation/run-policy freezing explicitly if later authorized. Retain all current model/provider/decoding/call limits.
2. At `KohakuWattBot.answer`, after optional Step 2/3 completion and **before** `refine_native`, prepare an immutable validated consumer context: question+unit hash, original requirements, original canonical packets, final chains/coverage, separately tagged recovered packets, technical statuses/count completeness and provenance. Do not mutate `native` or overwrite the original evidence receipt. Account for wrapper dict-vs-typed boundary explicitly.
3. Keep `refine_native` as the canonical proof boundary. An optional prompt-builder closure at the `source_prompt`/`proof_prompt` seam can present a bounded requirement/chain navigation section without creating new source evidence or a second proof verifier. If recovered evidence is admitted, the exact validated packets must enter the **same** packet list passed to prompt generation and `evaluate_source_bound`; merely attaching their IDs to a chain summary is unsafe. Specify a separately tested original-preserving merge and identity/line-coordinate policy first.
4. Distinguish supported source anchors, candidate context, contradictions, unresolved links and technical failures in the consumer representation. Do not let model-generated verdicts or requirement text masquerade as source text. Preserve alternatives and source quotations verbatim; refuse serialization that cuts a required bridge/header or changes truth status. Never force abstention solely from a nonauthoritative diagnostic.
5. Keep existing proof JSON, `evaluate_source_bound -> evaluate_proof -> fact_value`, candidate operand checks, source-derived citation IDs and final export validation unchanged. Any separate semantic proof contract is a deliberate later decision requiring its own tests, not implicit in the inventory.
6. Specify OFF-path exact equality tests for system/user request strings, evidence packets, verifier results, answer/citation serialization, provider call count and recovery behavior. Existing Step 2/3 OFF/ON fixtures supply starting patterns; they are not yet STEP 04 coverage.
7. Reuse saved synthetic/exposed packets and negative controls for offline design tests. An offline prompt integration can be verified without invoking a semantic model, but its real reasoning/answer accuracy must remain pending until explicitly authorized controlled inference. Do not turn STEP 03's PARTIAL result into a STEP 04 success claim.

**Inventory completion:** this report only. No STEP 04 code, flag, prompt, verifier or runtime integration was implemented. Existing working-tree changes and ignored reports were preserved.
