# Final decision: NO-GO

## Outcome

Jina loading was restored safely by resolving the authenticated cache path used by the previous successful pilot. Actual local Jina embedding (1024 dimensions), dense retrieval, BM25, source completion, evidence selection and context assembly completed for all ten frozen development questions. The run emitted 150 A-G / P-O context records, with zero provider calls, zero answer generations and no label or prediction access.

Among six independently source-verified questions, all 17 required literal source cues were already present in A and stayed present in D/E/F/G (complete cue bundle 6/6 for every arm). E/G reduced duplicates and request bytes versus D/F, but did not add any annotated cue. Four questions remain UNKNOWN. The evaluation is cue visibility, not semantic entailment, scientific correctness or answer quality. Token counts and independent distractor rate remain unavailable.

A verified table candidate was selected only for q029 (UNKNOWN); no table reached the six source-verified questions. q085's relevant row/header/value relationship is manually verifiable from authenticated source geometry, but the current adapter cannot export a partial verified relation while the rest of the table remains ambiguous. q389 remains noisy/uncertain.

## Decision

**NO-GO for a paid native A/B with the current Stage 8F challenger.** Keep A_native as the baseline. Do not promote D, E, F, G, or O. This is not evidence that the mechanisms cannot help other questions; it means this independent offline evaluation did not demonstrate the required evidence-quality improvement, and no native answer quality was measured.

A future A/B should wait for independently verified requirements where a challenger adds necessary evidence, a defensible distractor assessment, token/request budget accounting, and a new explicit authorization. The separate $1 authorization was not used and does not apply to this task.
