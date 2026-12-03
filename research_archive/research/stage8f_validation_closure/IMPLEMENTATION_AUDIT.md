# Stage 8F implementation audit

## Runtime and historical integrity

The verified offline evaluation used the existing Stage 8F path in `run_evidence_evaluation.py`; it did not replace Kohaku or change the canonical `candidate` profile. It reused the authenticated local Jina runtime, canonical dense index, FTS5 sidecar, Stage 8D source spans, table sidecar, and completion traces. The 24-question source cohort hash is `024405bb092faf290e51e741b0c4387bbfdb3b2d47dba69a2c2d1c8fe4b18670`; the unchanged development/reserved split hash is `d81c293df99c2ed4ef2f98f287d2129b3bc5689734dfbde9ed818ef406bf4cc0`.

The ten development IDs are q424, q029, q045, q529, q429, q072, q032, q538, q489, q097. Six have independently source-verified cue annotations; four remain UNKNOWN. The reserved eleven were not opened. This evaluation used original question text as the retrieval query because there are no frozen planner-query records for these ten IDs. It is genuine local retrieval, but not a reproduction of planner-generated native retrieval.

The historical v7 receipt and frozen contexts remain intact. Prior checks found A_native/A_P context and prompt hashes identical for 12/12 historical diagnostic questions and D_P matching the v19 X context hashes for 12/12. Those are replay identity checks, not answer-quality results. No canonical profile, index, source document, frozen prediction, or old receipt was changed.

## Selector and group behavior

The selector is a deterministic heuristic over authenticated groups. It greedily rewards marginal query-token feature coverage with IDF-like weights, anchors/units, novelty/complementarity and structural metadata, while accounting for redundancy and request size. This is **not** a scientifically verified sufficient-evidence test: generic query overlap can still favor irrelevant passages, and its own score is not used as the annotation oracle.

The closure correction accounts for evidence already present in the baseline when calculating marginal coverage. Authenticated cross-page continuation pairs are passed as atomic groups, including a pair that overlaps a baseline span but contributes its adjacent continuation. Exact authenticated span/text deduplication retains source identity/order. Focused tests cover this overlap case. Unrelated passages are not grouped merely by document or keywords.

Mode P preserves baseline-visible evidence and permits bounded additions. In the six source-verified questions, it retained 153/153 baseline IDs (100%) for A, D, E, F and G. Mode O is a serialized-request-byte ceiling, **not an equal-token budget**. Exact native-model tokenization was unavailable. O recorded displacement explicitly and retained 135/153 baseline IDs for A_O (88.24%), 128/153 for D/F (83.66%), and 126/153 for E/G (82.35%). These counts do not establish which displaced IDs were scientifically necessary.

## Table and hybrid limitations

The table adapter fails closed at the complete-table level; it does not expose a separately authenticated partial row/header relation. One verified table candidate appeared for q029, whose independent source requirement is UNKNOWN, so it cannot establish table answer coverage. No table candidate was selected in the six source-verified questions. F therefore matched D on those questions; G matched E. The q085 manually checked relation is documented separately and is not yet consumable through the existing adapter.
