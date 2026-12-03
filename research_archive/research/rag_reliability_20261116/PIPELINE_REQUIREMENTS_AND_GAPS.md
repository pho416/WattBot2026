# WattBot RAG requirements and failure analysis

## Scope and provenance

This review describes the current shared `wattbot/` tree, which was already extensively modified before this task. The project root is `/mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026`; the starting Git status contained 31 tracked-file changes plus numerous untracked files, including `wattbot/evidence_ordering.py` and `tests/test_evidence_ordering.py`. No pre-existing change was reset. The official score weights answer correctness and source citation; the stated original Kaggle score was 0.843. The 317-question inference is not run here.

Canonical new inference is `canonical_run` -> `SubmissionKohakuWattBot` -> `KohakuWattBot.answer` -> native Kohaku answer -> `KohakuWattBot.refine_native` -> `scientific.refine` -> source-bound evaluation and serialization. See [submission_run.py](../../../wattbot/submission_run.py), [kohaku_production.py](../../../wattbot/kohaku_production.py), [kohaku_live.py](../../../wattbot/kohaku_live.py), [scientific.py](../../../wattbot/scientific.py), and [submission_csv.py](../../../wattbot/submission_csv.py). The canonical profile is fixed to the same provider, model, decoding, request, and attempt limits; this review did not run inference.

## Diagnostic reconstruction: q243

The fresh q243 run is `outputs/runs/campaign_20261116_candidate_smoke_wiring_fresh`. Its real proof calls are saved under `outputs/research/backbone_api_budget/allocations/campaign_candidate20261116/` and are mapped by response IDs in the q243 checkpoint.

| Proof attempt | Serialized user prompt | Packets / docs | Dodge page 7 | Outcome |
| --- | ---: | ---: | --- | --- |
| 1 (`request-0019.json`) | 148,665 characters | 48 / 13 | absent | `insufficient`; asks for the specific benchmark/model/count link |
| 2 (`request-0020.json`) | 172,981 characters | 54 / 13 | packet 49 of 54 | `insufficient`; recognizes 6.1B but says the benchmark relationship is not identified |

The final serialized second request contains Dodge page 7, including the paper title “Measuring the Carbon Intensity of AI in Cloud Instances,” Table 2’s “11 models in our analysis” description, and lines 17–20: “6 Billion Parameter Transformer,” “large language model comprising over 6.1 billion parameters,” and its training details. Thus the requested benchmark -> analyzed model -> parameter-count relationship is **fully explicit in the final prompt**. It is not split across documents and was not truncated from the request. The source wording is “over 6.1 billion,” so the exact interpretation of “total number” still depends on the benchmark’s intended answer convention.

The relation was nevertheless late in a large, distractor-heavy prompt: packet 49/54, 13 documents, with the second request 24,316 characters longer than the first. This supports a context organization weakness, but it does not prove that position or distractors caused the model’s decision. A genuine interpretation limitation or prompt issue remains possible. The verifier did not reject a supported proof: the model returned `insufficient`, so strict verification was never asked to accept that answer. Abstention was correct for the received proof.

The older `round2e2_paid_pilot` q243 passed with an explicit answer proof citing the same Dodge page. Its serialized user message was 190,010 characters with 66 packets from 18 documents; the target was packet 61/66. The control and candidate proof requests had the same SHA-256 (`85e25d1a527d613cb14cbd293dcfe5e4054beca4df0a7a2ffb081e27bc6ae3d9`) and system-prompt hash matching the fresh prompt (`393d703343846185…`), but generated different raw replies; both answered q243. Both serialized `entities: ["In"]`. The pilot record says `fresh_native_inference=false`, `fresh_retrieval=false`, with evidence context “authenticated saved A plus candidate-only verified geometry”; its proof call was paid. Thus late placement, larger packet count, the source-opener entity, and the system prompt alone do not explain why the fresh run abstained. Evidence contents and the fresh-vs-saved retrieval path differ, so the exact causal factor is still unknown.

The offline saved-response replay in `outputs/research/e2e_evidence_wiring_fix/resumed/` reuses the fresh run’s two model responses and replays local retrieval/recovery without API calls. It finishes with 71 packets, 246,848 user-prompt characters and Dodge page 7 at packet 66; the replayed fresh response remains `insufficient` (`replay_status=REJECT`). Separately, the historical paid proof is passed directly to the source-bound verifier against the recovered packets and is accepted (`historical_proof_verifier_only.status=ACCEPT`). That acceptance establishes source membership for the old proof under the replayed packet set; it is not fresh inference and cannot establish that the model would now produce the proof.

This comparison rejects a strong “late position/context size alone caused q243” explanation. It does not reject context organization as a general risk: q243 contexts and evidence sets differ, and the exact useful relation may compete differently with other source contents. The ordering feature is therefore an offline-measurable hypothesis, not an established q243 fix. The current fresh run’s proof attempt 2 and raw response are in `outputs/runs/campaign_20261116_candidate_smoke_wiring_fresh/questions/q243.json`; exact fresh requests 19/20 and responses are under `outputs/research/backbone_api_budget/allocations/campaign_candidate20261116/`.

The fresh run policy is the candidate profile with `source_span_selection`, `question_page_recovery`, `operand_query_fallback`, `source_operand_verification`, and `table_geometry_adapter` enabled; `evidence_complete_selection` and `scope_operand_selection` are off. Model is DeepSeek Flash on Wafer, temperature 0, reasoning disabled; proof calls 19/20 are within the configured two-attempt bound. `evidence_ordering` is false. The on-disk run receipt matches the canonical feature/prompt contract, so the available evidence does not point to a miswired flag or changed model/prompt system as the q243 cause. The earlier pilot also had `source_operand_verification` and `table_geometry_adapter`, and reused saved A/native evidence rather than fresh native retrieval.

## Pipeline contracts and status

Status means **implemented** when enforced in the current path, **partial** when only some stages or answer forms are covered, and **missing** when no general mechanism exists. These are requirements, not claims that the LLM’s semantic judgment is deterministic.

| Stage / invariant | Status | Current implementation and limitation |
| --- | --- | --- |
| A. Question decomposition; preserve requested facts/entities/scope | Partial | `planning.analyze` extracts a maximum of three coarse clauses and regex entities/years. In q243 it serialized sentence-initial “In” as an entity. It does not build a general model-study-benchmark relation graph. |
| B. Dense retrieval with source anchors | Implemented for live path | Pinned Kohaku hierarchy and cached Jina embeddings preserve document/node/page metadata; the index is reused. Retrieval recall remains empirical. |
| C. Lexical/hybrid retrieval | Partial | Legacy BM25 modules/index exist, but `kohaku_live.pipeline` sets `bm25_top_k=0`; the active native path is not hybrid. |
| D. Reranking | Partial | Kohaku uses query frequency reranking, not a calibrated scientific relevance/scope reranker. |
| E. Hierarchical navigation/page recovery | Partial | Native hierarchy and bounded page recovery exist. Recovery can return a page but does not establish why it answers the exact requested relation. |
| F. Evidence selection/dedup/context packing | Partial | `native_packets` removes identical `(doc,page,text)` fingerprints and source IDs survive. Proof prompts retain many hierarchy/parent/child packets; no distractor-removal policy exists. Stable document-group ordering is now available behind `evidence_ordering`, but it is OFF in the canonical profiles. Recovery is bounded, but q243’s second prompt grew substantially. |
| G. Multi-passage relation binding | Partial | Source prompts request entity/scope bindings; optional evidence-complete/operand checks constrain same-document scope and exact source spans. Semantic entailment remains model-assessed; there is no canonical graph join across benchmark/model/study entities. |
| H. Source-bound proof | Implemented with disclosed semantic boundary | Proof facts point to packet IDs, source lines, source hashes, exact numeric spans/units, and arithmetic expressions. `scientific.refine` allows at most two attempts and one bounded recovery. |
| I. Verification, abstention, citations | Implemented for represented evidence | Original quote membership, numerical transcription, units/dimensions, arithmetic and citation membership are checked. Scope/meaning remain partly model-assessed. Failed proof can reject native fallback when selected. |
| J. Cost, checkpoints, reporting | Implemented | `RunBudget`, durable journals, source/config hashes, run-scoped checkpoints, fixed model/limits and smoke receipts constrain current canonical execution. This task did not dispatch or mutate a run. |

## Measurable contracts for future evaluation

1. **Required-fact coverage:** record each question-only requirement and whether at least one original source packet contains a source-coordinate-bound candidate; report recall before and after packing. Do not count a prompt instruction as evidence.
2. **Identity/scope:** each accepted operand has a source-bound entity, study/benchmark, year/scenario, metric and requested unit where applicable. Wrong model, wrong study, or a value copied from another document must fail closed.
3. **Relation preservation:** a multi-hop fact is supported by a source passage or explicit same-document source spans and verified common identity. Mere co-occurrence across unrelated papers is insufficient.
4. **Provenance:** every packet retains document ID, PDF hash, original page, source offsets/lines and table-cell/header/footnote coordinates where applicable. Reordering may not mutate these fields.
5. **Numbers/tables:** bind value, scale, units, scope, row label, header, statistic, and footnote. Keep the original-PDF representation authoritative and preserve geometry/source links.
6. **Relevance and distraction:** measure target-evidence rank and target-to-final-prompt retention, prompt length/token estimate, and position before/after; use distractor-heavy and wrong-scope controls.
7. **Sufficiency/recovery:** when an operand or relation is absent, the model should name the gap and bounded local recovery should target that gap. Relevant documents alone must not count as sufficient evidence.
8. **Abstention risk:** separately score supported-answer abstention and unsupported-answer acceptance. A ranking change must not loosen source proof/verification.
9. **Budget:** measure serialized request bytes, token estimates, proof calls, recovery work, and fixed-attempt limits. Ordering adds no model call and must retain the existing request ceiling.
10. **Regression/generalization:** keep exposed q222/q133 diagnostics separate from held-out permitted development; report table calculation, single-source, cross-document negative, missing-relation, unit/scope, truncation, and legitimate-abstention controls. Do not use protected labels.

## Falsifiable findings

### CONFIRMED DEFECT — false sentence-opener entity

- **Invariant:** Question entity metadata should not treat a sentence-initial function word as a named entity.
- **Observed:** `planning.analyze` uses a capitalized-token regex; the real q243 source prompt serialized `entities: ["In"]`.
- **Locations:** `planning.analyze` entity extraction; `source_selection.source_prompt` serializes the plan into `question_evidence_requirements`.
- **Minimal offline reproduction:** `source_prompt` for “In a benchmark …” and inspect `question_evidence_requirements.entities`.
- **For:** exact saved prompt shows `In` as an entity.
- **Against causal attribution:** no controlled fresh inference isolates this field; it may not have caused the abstention.
- **Correction:** remove only a sentence-initial opener from the optional JSON prompt plan when it actually starts the question in an opener construction; never edit question text/evidence. Keep it inside the opt-in feature until broader regressions pass.
- **Risk/detection:** “In” can be the chemical symbol for indium. The implementation removes it only when it matches the first question token and, for prepositions, is followed by a determiner/number; a regression confirms “What is the atomic number of In?” retains it. More domain-specific entity recall still needs evaluation.

### SUPPORTED HYPOTHESIS — late target passage in distractor-heavy proof context

- **Invariant:** relevant evidence should remain prominent in the exact serialized proof request under a fixed evidence set.
- **Observed:** q243 request 20 had 54 packets/13 docs; target page 7 was packet 49, and DeepSeek still refused after explicitly mentioning 6.1B.
- **Locations:** `native_packets`, `proof_prompt`, `scientific.refine`, and `KohakuWattBot.refine_native`.
- **Reproduction:** parse request 19/20, assert page 7 absent/present, compare position and content; no API is needed.
- **For:** source relation was complete in page 7 and request 20; target was late; context size increased.
- **Against:** the earlier paid proof succeeded with the same system prompt and opener entity, a larger 66-packet/18-document context, and page 7 at position 61/66; its retrieval evidence was not the same. This rejects position/size as a sufficient causal explanation. No controlled fresh inference isolates the context difference.
- **Smallest general correction:** stable whole-document relevance ordering of existing packets, with no filtering, joins, text edits, calls, or changed budget.
- **Risk/detection:** a lexical rank can promote the wrong-study number or reorder table context. Keep every packet/source ID and strict proof checks; add wrong-model/wrong-study and q222-style table controls.

### REJECTED HYPOTHESIS — target evidence absent from second proof prompt

The first prompt omitted Dodge page 7, but the second actual serialized prompt included it. The second refusal therefore cannot be explained by continued absence of that page. This rejection is limited to proof attempt 2; retrieval omission in attempt 1 is confirmed.

### REJECTED HYPOTHESIS — late placement or larger context alone caused q243

The earlier paid control and candidate q243 proofs used the same serialized request hash and system prompt, included the explicit Dodge page 7 relation at position 61/66, and had more packets/documents than the failed fresh prompt. Both answered; the exact raw outputs differed. These cases are not a controlled experiment over source evidence because the paid pilot reused authenticated native context while the fresh run performed current retrieval/recovery. They disprove the claim that a late target or larger packet count is by itself sufficient to force abstention. The opener-entity defect is also present in both successful paid prompts, so it is not a sufficient cause either.

### NOT YET TESTABLE — exact LLM cause after full relation was present

Saved traces cannot distinguish attention/position effects, semantic interpretation, ambiguous “over 6.1B” wording, or prompt design. Any causal claim requires a newly authorized, controlled paid experiment with identical model/decoding/budget and only the ordering feature changed. No such experiment is authorized here.

## Implementation gate and current boundaries

Before implementation, the reviewed baseline was collected and the proposed method is recorded in [RESEARCH_TO_CODE_DECISION_MATRIX.md](./RESEARCH_TO_CODE_DECISION_MATRIX.md). The selected feature is prompt-order-only and remains off unless the policy explicitly enables it. The source-bound verifier, frozen source IDs, index/PDFs, model/provider/decoding, page/request limits, budget ledgers, checkpoints, and all protected labels remain unchanged. Regression PASS is not claimed because the complete suite cannot collect in the available Conda environment; see [OFFLINE_ABLATION_AND_REGRESSION.md](./OFFLINE_ABLATION_AND_REGRESSION.md).
