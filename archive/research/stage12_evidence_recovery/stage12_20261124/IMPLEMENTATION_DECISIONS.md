# Implementation decisions (Stage 12)

Every new code path is opt-in and experiment-scoped under `repro/stage12/`. No production, pinned or historical file was modified.

## T: structured table retrieval → not implemented
Evidence: `BF_REUSE_EVALUATION.md` and `TABLE_FAILURE_TRACE.json`. q222's earliest failure is **lexical candidate recall**, not table extraction, structure or selection. BF adds only redundant values. No BD_C2_T.

## O: missing-operand recovery

### q220
- **Diagnosis:** no evidence-layer change is justified. Both operands (amazon2023 WUE 0.18 L/kWh; li2025b US 3.1 L/kWh) are in the exact BD_C2 request (`OPERAND_FAILURE_TRACE.json`).
- **Correction:** the earlier "missing operand" claim came from a quote-coverage probe defeated by line wrapping.
- **Remaining failure:** operand selection among distractors (4.52/4.35 L/kWh), which is reasoning and out of scope.

### q222 mechanism: rare-anchor co-occurrence recall (`repro/stage12/anchor_recall.py`)
A bounded FTS5 AND-query over the question's rare tokens, restricted to already-cited documents. It appends ≤2 nodes (≤6,000 B) at the C2 insertion point. It is a retrieval signal, not an answer gate, and a no-op otherwise. Before any real run, a test exposed a redundancy hole (a wrapping paragraph was inserted even when its sentence was already present), and that was fixed.

| Variant | Threshold | q222 | Cohort-17 changes | Independent (29) changes | Independent answer-evidence additions | Non-gold-document insertions |
|---|---|---|---|---|---|---|
| v1 (pre-registered) | DF ≤ 120 | **not recovered** (bloom DF = 133) | 4 | 3 | 0 | 2 cohort + 2 independent |
| v2 (post-diagnostic, disclosed) | DF ≤ 444 | **recovered** (Table 1 node inserted) | 8 | 20 | **0** | 4 cohort + 24 independent |

**Decision: BD_C2_O is NOT proposed.**
- v1 does not recover its diagnostic case.
- v2 recovers q222 only by firing on 69% of independent questions, without adding answer evidence to any of them, while inserting non-gold documents, i.e. distractor risk.
- Rare-entity co-occurrence is therefore a weak relevance signal on this corpus.

What would be needed instead is a candidate-recall change inside the lexical stage. Examples: length-normalization-aware BM25 (e.g. lower b), or a larger per-query limit followed by the existing bounded union. Either is a retrieval-wide change that needs its own ablation and was not attempted here.

## V: figure recovery, scoped tie insertion (`repro/stage12/figure_ties.py`)
- **Reuses unchanged:** `figure_vector_extractor` and `figure_evidence.collect_records/select_record/render_record`.
- **Only change:** when `select_record` abstains on a genuine scope tie of ≤2 maximal VERIFIED records, insert each record rendered **with its own caption** ("Figure scope: …").
  - Every value is labelled as measured from vector geometry with ±uncertainty.
  - Neither record is preferred, and nothing is selected by value.
  - Ties of more than 2, unit conflicts, and unverified or raster figures leave the request unchanged.
- **Result:** changes **only q565** among 46 questions (Fig. 4 per-step 2.870 s and Fig. 5 per-layer 1.970 s, both Sparse(bsz=1)). +2,066 B.
- **Opt-in challenger:** `BD_C2_V`.
- **Caveat:** q565 was the design case of Stage 10B. Its recovery is diagnostic and **not proof of generalization**.

## Integrated OTV
Not created. Only V survived, so `BD_C2_OTV` would equal `BD_C2_V`. Creating it would be a cosmetic variant.

## q511
Raster line chart (embedded PNG). The vector extractor correctly returns nothing, and no local OCR or vision model exists. The caption and in-text reference are already in both arms. Raster digitization (color-series trend against caption-mapped series) is feasible in principle but unvalidated. It was not implemented, per "do not download large models / call paid vision APIs".
