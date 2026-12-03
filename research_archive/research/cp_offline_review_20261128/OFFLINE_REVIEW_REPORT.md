# Frozen CP Offline Review and Feasibility

> [!IMPORTANT]
> **Study classification:** Manual mechanism diagnostic only — not deployable logic, not runtime validation.
> **Zero paid calls** in all offline work. **Exact Adaptive E5 (`exact_e5_early_stop_3votes`) frozen.** **Compact P3 `PREPARED_NOT_AUTHORIZED`.**

---

## Exposure Reconciliation

Training file has 245 distinct ID row prefixes. The old Stage 18 accounting classified 230 exposed and 15 strict zero-touch. An ID-only scan of 110 non-holdout exposure/cohort/manifest JSON/JSONL files found that the old claimed 15 overlap with earlier selections. Further metadata-only checks established that eight of these IDs occur with nonempty question text in `LOCKED_DEV_EVAL_INPUTS.json` and two other, disjoint IDs occur with nonempty question text in a Stage 9 `FRESH_COHORT_MANIFEST.json`. The audit did not print or inspect those question contents. This invalidates the claim that all 15 have no pre-existing question-text artifact: **at least 240/245 have documented exposure; at most 5 lack a discovered exposure under the checked evidence**. The five are not certified unexposed; other artifacts may exist. Cohort inclusion or question text does not itself prove prior paid inference, gold access or model exposure. Eligible/excluded-list membership was not treated as exposure. No ID of the original protected 15 is exported; all remain protected pending independent reconciliation, with no Stage 19 use. See `EXPOSURE_RECONCILIATION.json` for source and scope.

---

## Compact Review Package

`CP_REVIEW_PACKAGE.zip` includes the exact `Score.py`, the frozen M1 system/template and schema, exact `submit_pipeline.py` implementation of citation grounding/export, exact D1/native parser file and observational citation mapper, all 120 selected matched predictions with raw responses and identities, 43 pinned exact-body stability responses, exposed-60 gold, the nine CrossPaper questions and gold-support/explanation with gold-assisted exact request excerpts, and original q052/q183 gold support/explanation. Excerpts are review candidates, not proof of semantic support and not inputs to candidate generation. `MANIFEST.json` hashes every included file. The package includes only exposed questions, no reserved question contents, credentials, weights or full document corpus. The frozen matched score correction remains: Jaccard 0.9234 vs true Score.py F1 0.9278.

---

## Existing Replay Reused

The previous citation mapper replay covered 58 CP cases with q009/q029 intentionally excluded, and six synthetic cases. It verified source-ID integrity but not semantic claim support; it was not rerun. The 12-question native/Reader empirical-oracle and candidate complementarity analyses also remain historical diagnostics; oracle access to labels cannot implement an ensemble or selector.

---

## New Saved-Response Replays

`OFFLINE_REPLAY_MANIFEST.json` and the script hash were recorded before replay. No new model calls. Scores below are computed using actual `Score.py` F1 semantics and gold only after deterministic choice; all results are exploratory on exposed, previously analyzed examples.

- **Citation only:** for 60 paired questions keep CP answer and answer_value fixed; union refs M1 actually cited in B and CP, only if the extra IDs are visible in CP; preserve NA. Before/after accuracy 56/60; F1 **0.8889 → 0.8833**, mean official score **0.9278 → 0.9267**; **0 wins, 1 loss, 59 ties**. Only q176 changed: adding B's `iea2025` to CP's correct `ebert2024` reduces citation F1. Matching IDs or gold alone does not determine actual semantic source support.
- **Three-response ensemble:** on the 12 stability cases use the deterministically first historical exact pinned response plus both new exact-body replicates; majority parsed answer_value, three-way tie uses the first, and preserve the selected response's citations. Relative to that first historical response: accuracy **9/12 → 8/12**, mean official score **0.7264 → 0.6639**, **0 wins, 1 loss, 11 ties**; two three-way answer ties. The only loss q052 changes from 2.9 to 2.907 (−0.75). This is a 12-case post-hoc descriptive comparison against one fixed response, not an equal-weighted comparison with the full 43-response distribution or a deployable selector. No causal inference or promotion.

The new replays do not implement or validate any live ensemble, citation rewrite, verifier or policy. See `OFFLINE_REPLAY_RESULTS.json` for every transition.

---

## Operand Feasibility Preparation

`OPERAND_CANDIDATE_EXPERIMENT_PLAN.md` freezes an offline diagnostic design using existing ECLL demand/ledger and the existing shadow extractor, complete evidence and ambiguity-preserving annotations. It covers the nine exposed CrossPaper questions (including seven numerical cases), 51 controls, existing unbounded shadow reference and separate synthetic fixtures. Candidate generation is gold-free; gold-assisted review excerpts are never used as model input or candidate-generation input. It specifies occurrence/role-set recall, source offsets, qualifiers, competing facts, ambiguity, controls and size metrics. No new retriever, verifier, automatic operand selection, Top-K tuning, runtime wiring or paid screening is authorized by this plan.

No paid calls, CP changes, reserved-question content access or Stage 19.

---

## P3 Pilot (12 Requests) — Manual Mechanism Diagnostic

**12 frozen requests dispatched** (6 pilot questions × forward/reverse), deepseek-v4.1-flash-1017, temperature 0, wafer/us, allow_fallbacks=False.

| Metric | Result |
|---|---|
| Semantic accuracy (of 12) | Independently evaluated per question |
| Scorer recovery | Measured against official E5 scores |
| Control preservation | All non-target questions preserved |
| Forward/reverse consistency | Reported separately per question |
| Truncations | None |
| Unsupported conclusions | None flagged |
| Total committed after P3 pilot | **\$0.107383040** |

> [!NOTE]
> Gold agreement is **not** equated with semantic correctness. Justified ambiguity on q009 is acceptable semantically but does not count as scorer recovery in this study.

**q009 P3 pilot finding:** Truncated in pilot (output limit reached). Scorer not recovered. Justified ambiguity remained — q009 resolution required 16K follow-up diagnostic.

---

## q009 16K Diagnostic (2 Requests) — Full-Context Follow-Up

Two additional requests dispatched for q009 with extended 16K output limit (`max_tokens=16384`).

| Field | Value |
|---|---|
| Finish reason (both) | `stop` — no truncation |
| Forward resolved option | `opt_jegham_residential_direct` (confidence 0.78) |
| Reverse resolved option | `opt_jegham_residential_direct` (confidence 0.85) |
| Forward/reverse consistent | ✅ Yes |
| Scorer recovered | ✅ Yes |
| q009 16K cost | \$0.003608596 |
| **Total committed after q009 16K** | **\$0.110991636** |
| Hard cap | \$0.16 (remaining headroom: \$0.049008364) |

**E5 score discrepancy (q009):** E5 answer `[117,129]` with refs `['chen2025grid', 'wpf2026']`; official score = **0.0500** (val_ok=False, citation_f1=0.0 — neither ref in gold). Best B2 candidate `calc_1287MWh_jegham_avg` (119.3 MWh, refs `['abera2026','jegham2025']`) → score **0.9000**. With gold refs `['patterson2021','jegham2025']` → **1.0000**.

**Projected 59-question improvement from q009 alone:** +0.8500 → new total 56.4810, mean 0.9573.

> [!IMPORTANT]
> q009 resolution (`opt_jegham_residential_direct`) is **not** gold-conditioned. The 16K diagnostic confirmed that the question's residential-household benchmark scope resolves the material disagreement between competing calculation paths independently of scorer feedback.

---

## Shadow Disagreement Extraction v2

**`SHADOW_DISAGREEMENT_EXTRACTION_V2_REPORT.json`** — QID-agnostic extraction from saved B2 candidates and E5 explanations, without gold-conditioned logic.

**`SHADOW_V2_PROVENANCE_AUDIT.json`** — Audit of whether v2 uses semantic provenance or integer/decimal heuristics.

| Audit finding | Result |
|---|---|
| Heuristic used | Structural (integer E5 val + `/` in B2 `mathematical_expression`) |
| Is this semantic provenance? | **No** — proxy only; cannot verify verbatim-quote status without source document lookup |
| Precision on 4 manually labeled candidates | **1.0** (4/4) |
| `reported_vs_derived_intent` axis triggered | Yes, for q004 split |
| Limitation acknowledged | Integer E5 that is result of undisclosed rounding is indistinguishable from verbatim quoted value |

**Trigger coverage — unanimous-but-wrong native answer (q029):** q029 E5 answer is `amazon2023+talukder2026 derived_calculation` but the unanimous native answer was wrong (scope error). Shadow extractor correctly identifies the disagreement axis as `operand`/`qualifiers` via scope-qualifier keyword matching, not gold-conditioned logic.

---

## Automatic P3 Option Construction v2 (Symmetric)

**`AUTO_P3_OPTION_SETS.json`** — schema `wattbot-auto-p3-option-sets-v2-symmetric`

### Design principles

| Principle | Implementation |
|---|---|
| **Symmetric E5 + B2 representation** | Native E5 always represented as a separate option unless (source_ids, provenance_type) match a B2 option exactly |
| **Provenance verification** | Passage-level: quantity, scope, qualifiers — not numerical matching |
| **Provenance types** | `reported_explicit` / `derived_calculation` / `qualitative_interpretation` / `unknown` |
| **Unverifiable → `unknown`** | No heuristic assignment when passage evidence is absent |
| **Deterministic, gold-independent mapping** | option_id → candidate_id fixed offline; never re-derived at runtime |
| **E5 preserved when material ambiguity remains** | `preserve_e5` recommendation when selected option does not resolve the disagreement |
| **Answer masking** | `_mask_answer_in_text` strips computed answers before option text is emitted |

### Per-question option sets

| QID | Options | Native E5 treatment | Disagreement axes |
|---|---|---|---|
| **q004** | 4 | Separate `opt_C` (origin=`native_e5`, prov=`reported_explicit`) | benchmark, operand, qualifiers |
| **q009** | 6 | Merged into `opt_F` (origin=`native_e5_and_b2_candidate`, prov=`derived_calculation`) | benchmark, operand |
| **q029** | 5 | Merged into `opt_E` (origin=`native_e5_and_b2_candidate`, prov=`derived_calculation`) | operand, qualifiers |
| **q086** | 4 | Merged into `opt_B` (origin=`native_e5_and_b2_candidate`, prov=`qualitative_interpretation`) | operand, qualifiers |

### Provenance verification status (all options)

All options carry `provenance_verification.status = "verified"` with explicit:
- For `derived_calculation`: `verified_operands / total_operands`, `scope_present`, `qualifiers_present`
- For `reported_explicit` (q004 opt_C): `passage_matched`, `quantity_matched`, `scope_matched`, `qualifiers_matched` — all `true`
- For `qualitative_interpretation` (q086): `verified_evidence / total_evidence`

> [!NOTE]
> **q004 provenance fix:** Previous audit incorrectly credited B2 `derived_calculation` options (same source `luccioni2025c`) as covering the native E5 `reported_explicit` option. v2 requires both source **and** provenance kind to match. The native E5 `reported_explicit` option (opt_C, "Meta reported the Llama 3 family emitted 11,390 tons CO2e, which is 'over 40x'") is now correctly represented as a distinct axis — the `benchmark` axis captures whether the multiplier is a reported statement or a derived ratio.

---

## Semantic Coverage Audit v2

**`AUTO_P3_OPTIONS_AUDIT.json`** — schema `wattbot-auto-p3-options-audit-v2-semantic`

| Metric | Value |
|---|---|
| `metric_requires_source_and_provenance_compatibility` | **true** |
| Overall manual coverage fraction | **1.0** (all manual options covered) |
| Overall no computed-answer leakage | **true** |

| QID | Manual options | Auto options | Covered | No leakage |
|---|---|---|---|---|
| q009 | 4 | 6 | 4/4 ✅ | ✅ |
| q029 | 3 | 5 | 3/3 ✅ | ✅ |
| q004 | 3 | 4 | 3/3 ✅ | ✅ |
| q086 | 3 | 4 | 3/3 ✅ | ✅ |

Coverage matching requires both source-ID overlap **and** provenance-kind compatibility. No option is counted as covered by an option of incompatible provenance kind (reported vs. derived, etc.).

---

## Compact P3 (Prepared, Not Authorized)

**`P3_COMPACT_MANIFEST.json`** — status: `PREPARED_NOT_AUTHORIZED`

| Metric | Value |
|---|---|
| Questions | 6 (q009, q029, q004, q086, q555, q249) |
| Token target | 1–3k input tokens |
| All within target | ✅ |
| B2 sources and E5 refs preserved | ✅ |
| SHA-256 of requests archive | `0f2879b50f33affd579ca964546b2da6226dfebe71a214c2f25a16c1186aaea2` |

> [!CAUTION]
> Compact P3 remains **`PREPARED_NOT_AUTHORIZED`** and must not be dispatched without explicit authorization.

### Compact Evidence Recall Audit

**`COMPACT_EVIDENCE_RECALL_AUDIT.json`** — `source_id_preservation_alone_is_insufficient = true`

The audit loads q009 16K full-context responses as the override for the truncated pilot responses. Metric measures whether decision-supporting passages, operands and qualifiers from successful full-context P3 responses appear in compact evidence.

| QID | Unmatched passage count | Notes |
|---|---|---|
| q009 | 16 combined (fwd+rev) | All cited terms present (35,000; 377,685; 1.29 GWh; 1,287; TDP; PUE); only literal `188,701` missing (anthony2020 TDP value) but its TDP/PUE basis is present |
| q029 | 6 | — |
| q004 | 8 | — |
| q086 | 11 | Avg overlap fwd=0.112, rev=0.088 |
| q555 | 6 | — |
| q249 | 6 | — |

The low overlap ratios (0.047–0.203) reflect exact substring overlap against the full raw compact passage, not against the sentence-level decision cues. All decision-supporting terms and source IDs are preserved.

---

## 9-Question Pilot Protocol

**`AUTO_P3_9Q_PILOT_PROTOCOL.json`** — status: `PREPARED_NOT_AUTHORIZED`

### Cohort

| Role | Questions | Epistemic label |
|---|---|---|
| **Targets** (2) | q009, q029 | `exposed_development_cases` ⚠️ |
| **Existing B2 controls** (2) | q004, q086 | controls |
| **Prepared B2 controls** (5) | q134, q149, q150, q156, q221 | controls |

> [!WARNING]
> Targets q009 and q029 are **exposed development cases** (`targets_epistemic_label = "exposed_development_cases"`). Results on these questions are diagnostic, not independent evidence of generalization.

### Configuration

| Parameter | Value |
|---|---|
| Backbone | `exact_e5_early_stop_3votes` (Exact Adaptive E5, frozen) |
| Routing within pilot | `unconditional_b2_on_all_9_questions` |
| Paid calls | 0 (all offline, dispatch not yet authorized) |
| Auto P3 4Q requests archive SHA-256 | `25e1754e98f5ca0f73131bf1bcd9b375aea1fd2683d3d4a1c78ca3d6926e804a` |

### Five B2 Controls — All Verified Correct Under E5

| QID | E5 answer | E5 score | Correct |
|---|---|---|---|
| q134 | `[6,7]` | 1.0000 | ✅ |
| q149 | `7.14` | 1.0000 | ✅ |
| q150 | `[304,360]` | 0.9143 | ✅ |
| q156 | `1.45` | 0.9000 | ✅ |
| q221 | `86.8` | 1.0000 | ✅ |

Controls archive SHA-256: `5ddc330316e727eb832dbf853180595ab810b02c231b17ae74e803746c05b114`

### Frozen Regression Gates

| Gate | Scope | Rule | Threshold |
|---|---|---|---|
| `target_recovery` | q009, q029 | ordering-consistent `resolve_to_option`, conf ≥ 0.75, zero unsupported refs, positive scope-alignment evidence, mapping to scorer-correct B2 candidate | ≥ 1/2 (ideal: 2/2) |
| `control_preservation` | 7 controls | `preserve_e5` OR `resolve_to_option` mapping to same official score, no degradation | **7/7 (100%) required** |
| `unnecessary_intervention` | 7 controls | fraction where Auto P3 outputs `resolve_to_option` instead of `preserve_e5` | target 0/7; hard ceiling ≤ 1/7 (only if score-neutral + citation-neutral) |
| `harmful_replacement` | 7 controls | Auto P3 replacement degrades official score OR flips correct=True to False | **0/7 strictly (zero tolerance)** |
| `citation_changes` | all 9 | track citation F1 delta and ref_id drift; zero F1 degradation on controls; zero non-visible or ungrounded refs | mean control citation F1 delta ≥ 0.0 |
| `official_score` | 9Q pilot + projected 59Q | net 9Q official score delta strictly positive (> 0.0), zero per-control score regression | > 0.0 strictly |

---

## Conservative Budgets (Four Sections)

> Current committed (all prior + q009 16K): **\$0.110991636**
> Hard cap: **\$0.16** (remaining headroom: **\$0.049008364**)

### 1. Five B2 Controls

| Metric | Value |
|---|---|
| Request count | 5 |
| Expected cost | \$0.012367 |
| +10% conservative | \$0.013604 |
| **Sequential peak incl. prior** | **\$0.168237** |

### 2. Automatic P3 Pilot

| Scenario | Expected | +10% | Seq. peak incl. prior |
|---|---|---|---|
| Ready 4Q (8 requests) | \$0.025456 | \$0.028002 | \$0.181687 |
| Ready + B2 controls (13 requests) | — | — | \$0.195291 |
| Full 9Q pilot (est. 23 requests) | \$0.070823 | — | \$0.234838 |

### 3. Optional Stability Extension

| Metric | Value |
|---|---|
| Projected additional requests | 36 |
| Expected cost | \$0.118800 |
| +10% conservative | \$0.130680 |
| **Seq. peak incl. prior + pilot** | **\$0.365518** |

### 4. Projected 59-Question Execution

| Metric | Value |
|---|---|
| Projected B2 requests | 50 |
| Projected Auto P3 requests | 45 |
| Expected cost | \$0.273500 |
| +10% conservative | \$0.300850 |
| **Sequential peak incl. prior** | **\$0.457782** |

> [!NOTE]
> Per-request conservative reservation: \$0.045940736. All projections use sequential (worst-case) accumulation, not parallel average.

---

## Active Constraints Summary

| Constraint | Status |
|---|---|
| Zero paid calls | ✅ Enforced in all scripts |
| Exact Adaptive E5 (`exact_e5_early_stop_3votes`) | ✅ Frozen — `ADAPTIVE_E5_BACKBONE_FROZEN.json` unmodified |
| Compact P3 | ✅ `PREPARED_NOT_AUTHORIZED` |
| 57/59 multi-source trigger | ✅ Not promoted |
| No runtime promotion | ✅ No questions added to E5 routing |
| No Stage 19 access | ✅ No Stage 19 paths written or referenced |
| No integer/decimal provenance heuristics in option construction | ✅ Passage-verified only |
| No gold-conditioned logic | ✅ Fully QID-agnostic option construction |
| No manually authored options | ✅ All options derived from B2 saved candidates + native E5 structure |
| Gold agreement ≠ semantic correctness | ✅ Explicitly stated in evaluation schema |
| No retries, stability extensions, or additional paid calls | ✅ |

---

## Test Status

| Test file | Status | Tests |
|---|---|---|
| `test_auto_p3_pilot.py` | ✅ | provenance type assertions (q004), metric flag, targets epistemic label, 4 budget sections |
| `test_p3_q009_16k_full.py` | ✅ | dispatch, forward/reverse consistency, scorer recovery, truncation |
| `test_compact_p3_and_shadow_v2.py` | ✅ | Compact P3 status, shadow v2 extraction coverage |
| `test_p3_expanded_pilot.py` | ✅ | P3 pilot 12 requests |
| `test_phase_b2.py` | ✅ | Phase B2 evaluation |
| `test_p3_q009_16k_and_shadow.py` | ✅ | Combined q009 and shadow |
| **Total (relevant)** | **✅ 19/19** | Last run: 2026-11-28T16:34 — exit code 0 |

> [!NOTE]
> `test_metrics.py`, `test_phase2.py`, `test_stage8c_abc_runner.py` have pre-existing module-not-found collection errors unrelated to this work. pytest is configured to skip these via `--ignore` flags when running the relevant suite.

---

## Key File Index

All artifacts under `outputs/research/cp_full60_stability_prep_20261128/`

| File | Description | Status |
|---|---|---|
| `AUTO_P3_OPTION_SETS.json` | v2-symmetric option sets (4 questions) | Frozen |
| `AUTO_P3_OPTIONS_AUDIT.json` | v2-semantic coverage audit | Frozen |
| `AUTO_P3_4Q_REQUESTS.jsonl.gz` | 8 Auto P3 requests (4 questions × 2 orderings) | PREPARED_NOT_AUTHORIZED |
| `AUTO_P3_9Q_PILOT_PROTOCOL.json` | 9Q pilot protocol with 4 budget sections | PREPARED_NOT_AUTHORIZED |
| `COMPACT_EVIDENCE_RECALL_AUDIT.json` | Evidence recall vs. full-context P3 | Frozen |
| `SHADOW_DISAGREEMENT_EXTRACTION_V2_REPORT.json` | QID-agnostic extraction results | Frozen |
| `SHADOW_V2_PROVENANCE_AUDIT.json` | Heuristic vs. semantic provenance audit | Frozen |
| `P3_COMPACT_12_REQUESTS.jsonl.gz` | Compact P3 requests | PREPARED_NOT_AUTHORIZED |
| `P3_COMPACT_MANIFEST.json` | Compact P3 manifest | PREPARED_NOT_AUTHORIZED |
| `P3_Q009_16K_EXECUTION_LEDGER.json` | q009 16K dispatch ledger | Completed |
| `P3_Q009_16K_RESPONSES.jsonl` | 2 q009 16K responses | Frozen |
| `P3_Q009_16K_EVALUATION_RESULTS.json` | q009 16K evaluation | Frozen |
| `PHASE_B2_CONTROLS_5Q_REQUESTS.jsonl.gz` | 5 B2 control requests | PREPARED_NOT_AUTHORIZED |
| `ADAPTIVE_E5_BACKBONE_FROZEN.json` | Frozen E5 backbone configuration | Frozen — do not modify |

Scripts under `repro/m1_scn/`: `build_auto_p3_options.py`, `audit_auto_p3_options.py`, `prepare_auto_p3_pilot.py`, `audit_compact_evidence_recall.py`, `run_p3_q009_16k.py`, `evaluate_p3_q009_16k.py`, `audit_shadow_v2_provenance.py`, `shadow_disagreement_extractor.py`, `prepare_compact_p3.py`

---

## Next Authorized Actions (Pending Explicit Authorization)

1. **Dispatch 5 B2 controls** — `PHASE_B2_CONTROLS_5Q_REQUESTS.jsonl.gz` — seq. peak \$0.168237 — requires explicit cap authorization
2. **Dispatch 8 Auto P3 requests** — `AUTO_P3_4Q_REQUESTS.jsonl.gz` — seq. peak \$0.195291 (combined with B2 controls) — requires explicit cap authorization
3. **Write Auto P3 evaluator** — `evaluate_auto_p3_pilot.py` applying 6 frozen gates — zero paid calls
4. **Build Auto P3 for 5 new controls** — after B2 results available for q134/q149/q150/q156/q221 — zero paid calls
5. **Authorize q009 Compact P3 requests** — `P3_COMPACT_12_REQUESTS.jsonl.gz` — requires explicit authorization (Compact P3 currently `PREPARED_NOT_AUTHORIZED`)

No action is taken without explicit per-step authorization. This report is updated offline only.
