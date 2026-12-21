# Targeted evidence-loss and answer-form diagnosis (candidate_v2 f3f26fd1)

Offline only: USD 0, no production change.
- **Gold access:** read through an explicit 119-id allowlist of exposed questions (`allowlist.py`: Phase 2 cohort 60 + dev 59); the protected key is never read.
- **Incident:** the zero-touch incident is recorded in `docs/research/DECISION_LOG.md`.
- **Artifacts:** in `trace/`:
  - `IN_*.json`, `build_*`, `obs_*/OBSERVATION.json`
  - `TRACE_RESULTS.json`, `observe_build.py`

## 1. Evidence-loss trace (q011, q281, q083)

**Reconstruction method.** Planner queries were parsed from the authenticated Phase 2 planner responses; they equal the recorded `final_queries`, and P1 was not triggered. The build ran the unchanged production configuration (`wattbot cp build`, frozen B5, RAFR seed cache).

**Identity.** All three rebuilt requests are byte-identical to production (final and CP request sha256). This holds both for the plain rebuild and for the observer rebuild. The observer wraps lexical search, dense search and the packer at runtime, records deeper ranks in separate calls, and leaves the production call results unchanged.

| Question | Decisive node | Sparse (BM25 / BM25L / fused, per query) | Dense (deep rank, per query) | Fusion → packer | Recovery | Final M1 | Earliest loss |
|---|---|---|---|---|---|---|---|
| q281 | `dodge2022:sec10:p12:s210` ("most efficient region to average 200 … 755") | q1: 12 / 34 / 16 (returned); **q2: 1 / 2 / 1 (returned)**; q3: — / 1286 / — | not in top 16 (q2 rank 165) | fused rank 5 of 41; packer candidate 6 of 65; **omitted: `supplemental_span_limit`** | not triggered for it | absent | **Packer (Stage 16 V2)** |
| q011 | `luccioni2024:sec10:p14:s194` (Table 3 with Flan-T5-xxl 11B / 11.48) | not in BM25 top 192, nor BM25L top 2000, for any query; the sibling prose sentence s191 reaches only fused rank 28 (q1) | not in top 400 for any query; the parent paragraph is rank 35 (q1) | never a candidate | no trigger fired | absent | **First-stage retrieval (sparse and dense)** |
| q083 | `patterson2021:sec7:p13` (GPT-3 1287 MWh) | fused 163 / — / 196 | **q2 rank 16 with score equal to the k-th score (tie at the cutoff)**, not returned | not a candidate | **selected by recovery (T_second_doc)** | **present** (character offset 162K of 166K) | **Not lost.** The model cited the secondary chen2025grid figure that appears first in the context. This corrects the Phase 2 report. |

**q281 packer decision (exact).**
- Marginal coverage is 0 for all 65 candidates, because the dense block already covers every query token.
- Utility therefore equals (retrieval + 0.30 × subquery_rel) × doc_factor × overlap × size.
- For s210: retrieval 0.131, subquery_rel 0.317, giving an undamped utility of **0.226**. That would rank second in the pool.
- dodge2022 already has 13 unique dense spans, so doc_factor = 1/(1 + 0.06 × 13) = **0.562**, and the utility falls to **0.127**.
- The 16th and last selected span scored 0.141, while all 16 selected spans came from fused ranks 1–40. Eleven of them come from documents with no dense span (doc_factor 1.0).
- The damping treats "this source is already represented" as "this evidence is already covered", but none of dodge2022's 13 dense spans contains the measurement.

**Common recovery opportunity: none.** The three cases have three different boundaries: packer selection (q281), first-stage recall of a table node (q011) and answer attribution (q083). Only q281 has a small, provable fix.

## 2. Answer-form mechanisms

| Question | Mechanism | Evidence | Deterministic fix? |
|---|---|---|---|
| q432 | **Scalar/list representation + scorer convention.** Correct entities were extracted (3/3 samples). | The scorer accepts "[GPT-4,Claude-3.5]". However, identical "which two X" questions q055, q176 and q451 have "A and B" golds that list output would break (scored: 3 losses). Only 1 of 40 allowlisted categorical golds is list-form. | **No.** This is a gold-format inconsistency; leave it. |
| q045 | **Point vs. range interpretation.** | All 4 samples saw both "more than 365 million gallons a year" and "1–5 MGD"; 3/4 converted the latter. The verifier cannot bind "gallons" (no such unit in its vocabulary) and has no shape mismatch type. A rule "range answer, no range cue in the question" fires on 4 correct range answers (q032, q134, q150, q326). Scope v2 already says to prefer a directly reported figure and compute only when conversion is required. | **No.** A deterministic check would need a question-specific rule. |
| q441 | **Redundant contextual qualifier.** | The answer prefixes "global" although the question already supplies "globally" (3/3 samples). The reasoning shows no granularity rule ("answer_value should be … maybe"). | No (see below). |
| q291 | **Redundant restated object.** | The answer appends "of its initially proposed development", which is the question's own object (3/4 samples; 1/4 gave the gold). | No (see below). |
| q293 (dev counterexample) | **Essential qualifier dropped.** | The model trimmed the source term "real income effect" to "income effect" to fit the question's "two-word" request. | n/a |

**Why q291 and q441 need a semantic instruction, not a lexical rule:**
- Correct cohort answers contain question words in the *same surface form*:
  - "time of day" is listed verbatim in q464's question
  - "Power Distribution Unit" (q508)
  - "idle power" (q517)
  - "Time rebound effects" (q054)
  - "direct" (q292)
- Any edge-stripping of question tokens breaks 3 of these 5 answers.
- The distinction is the *role* the words play: in q441 and q291 they fill another slot of the question; in the controls they are part of the answer term.
- Since shorter is not better (q293), the instruction must preserve the source's term and remove only restated question content.

## 3. Recommendation (two interventions)

### A. Evidence recovery: query-top-1 admission in Packer V2

- **Location:** `repro/stage16/fusion_packer_v2.py::fusion_preserving_select_and_pack_v2`, which is reached via `submit_pipeline` through `frozen_b5_config`.
- **Change:** before the utility loop, admit a candidate whose per-subquery lexical rank is 1 (`query_ranks`, already computed) and that is not already dense-visible. It still passes the existing dedup/containment checks and the byte budget, and it counts against the existing 16-span limit.
- **Alternative:** the equivalent narrower variant exempts such candidates from `dense_doc_alpha` damping only.
- No new parameters are needed beyond "rank 1".
- **Coverage:** q281, confirmed offline. That it would then answer 200 is likely but unverified. q011 and q083 are not covered.
- **Risks:**
  - It displaces the lowest-utility supplemental span.
  - It reopens frozen component `retrieval_b5` (new fingerprint).
  - Its effect on other questions is unknown until measured.
- **Minimal validation (staged):**
  1. *Zero cost:* offline rebuild of the 119 allowlisted questions with and without the change. Count the requests that change and list the admitted and displaced nodes. This needs authorization beyond the three questions authorized here.
  2. *Paid:* M1 answer stage only, on the changed requests plus 5 unchanged controls. About 3 samples per question, roughly USD 0.003 per question.

### B. Answer form: categorical answer-value term fidelity (conditional M1 addendum)

- **Location:** a gated function in `wattbot/cp_scope_v2.py`, applied at the `make_scope_v2_request` call in `wattbot/cp_inference.py`. Its gate fires only when `answer_unit == "is_blank"` and the question is not True/False.
- **Precedent:** the conditional-gating pattern of Scope v2.1. This is not a new general Scope variant.
- **Text (two bullets):**
  - "For a non-numeric answer, set answer_value to the source's own term for the asked-for item, complete and verbatim."
  - "Leave out words that only repeat a qualifier or object the question already states (for example, do not prefix 'global' when the question says 'expanded globally'), but never drop or reword words that belong to the source's term itself, even if the question also uses them."
- **Coverage:** q291 and q441 (+1.50 points, +0.025 on this cohort). It may also stabilize q507. It does not cover q432 or q045.
- **Risks:**
  - Under-extraction of the q293 type.
  - Damage to the 5 question-word controls.
  - Prompt and fingerprint change (M1 prompts are currently frozen).
- **Minimal validation:**
  - Targets: q291 and q441.
  - Mandatory controls: q293, q054, q292, q464, q508, q517, q055, q176, q451 and q507.
  - Plus the remaining allowlisted categorical questions, about 30 questions in total at 3 samples each: roughly USD 0.08.
  - Accept only with 0 control losses.

**Not recommended:**
- A list-format rule (q432).
- A verifier shape rule (q045).
- A q011 table-retrieval fix. It needs first-stage representation work, not a small change.
- A q083 citation intervention, beyond the existing Layer 2.

**Order:** start with A step 1, which is free, deterministic and the only provable defect found. Run B's paid validation only after approval.
