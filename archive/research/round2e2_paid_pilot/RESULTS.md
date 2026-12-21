# ROUND 2E.2 real paid pilot — targeted improvement

**CANDIDATE: 3/3 correct, citation F1 1.000, official WattBot Score 1.000. CONTROL: 2/3 correct, citation F1 0.666667, official Score 0.683333.** q222 improves; q243 and q133 retain correct answers and citations. These are fresh real proof-head predictions on three exposed development diagnostics, not independent validation or a full end-to-end RAG rerun.

## Exact predictions and grading

| Question | Variant | Exact answer_value | ref_id | Value correct | Citation F1 | Official row score |
| --- | --- | --- | --- | --- | --- | --- |
| q222 | CONTROL | `is_blank` | `is_blank` | False | 0.000 | 0.050 |
| q222 | CANDIDATE | `24.70514851485148514851485148514851485149` | `["gao2025"]` | True | 1.000 | 1.000 |
| q243 | CONTROL | `6100000000` | `["dodge2022"]` | True | 1.000 | 1.000 |
| q243 | CANDIDATE | `6100000000` | `["dodge2022"]` | True | 1.000 | 1.000 |
| q133 | CONTROL | `H100` | `["griggs2024"]` | True | 1.000 | 1.000 |
| q133 | CANDIDATE | `H100` | `["griggs2024"]` | True | 1.000 | 1.000 |

The official scorer was executed unchanged, after freezing all six prediction files. Only q222/q243/q133 label fields were selected for grading; other protected/hidden answers were not used. Score.py SHA-256: `73f3099ae1e680f71abddc5be8a6fd462c693ad021289acf3022f261c7edd5c4`. The control's q222 abstention receives the scorer's 0.05 row score; it is not counted as a correct answer.

## What the real model selected

CANDIDATE q222 generated its own two-cell proof against `gao2025:pdf-geometry:p21:ccea32c8e5d02d332522`: row 1/column 5 = `1247.61`, row 0/column 5 = `50.5`. Its generated expression divides Gemma2 by BLOOM. Existing numeric/Decimal validation and source-constraint verification accept it. The original `50.5a` token, superscript, exact table-local definition, row identities, header and coordinates remain in the evidence/proof receipts. The model was not supplied the deterministic offline proof or an answer template containing these target operands.

CONTROL q222 also generated the two intended Gao values from flat evidence. Its first and retried proofs both failed with `Unit is not present in the original bound source/header`; the flat numeric row cannot bind the separate tCO2e unit using those selected lines. Under the unchanged control policy, it returned the historical native `is_blank` abstention. Thus this pilot demonstrates repair of the source-structure-to-proof stage. It does not show a retrieval win or prove that the candidate alone recognized the relevant numbers.

q243 generated `6100000000` with `["dodge2022"]` in both arms. q133 generated `H100` with `["griggs2024"]` in both arms. Candidate has no rejected final proof, native fallback or abstention. Control has one final native fallback/abstention, following two rejected q222 proofs. No API/transport failures occurred.

## Actual usage and cost

| Question | Variant | New requests | Input tokens | Output tokens | Cached input tokens | API seconds, summed | Actual USD |
| --- | --- | --- | --- | --- | --- | --- | --- |
| q222 | CONTROL | 2 | 81117 | 427 | 0 | 5.973 | 0.003133712 |
| q222 | CANDIDATE | 1 | 45070 | 244 | 40320 | 1.746 | 0.0006962 |
| q243 | CONTROL | 1 | 57148 | 132 | 0 | 2.148 | 0.002123328 |
| q243 | CANDIDATE | 1 | 57148 | 114 | 57088 | 2.070 | 0.00063004 |
| q133 | CONTROL | 1 | 90350 | 128 | 0 | 2.459 | 0.0033166 |
| q133 | CANDIDATE | 1 | 90350 | 152 | 90240 | 1.872 | 0.00098236 |

Seven NEW physical OpenRouter requests: six paired first calls and one bounded control-q222 proof retry. Total actual cost **$0.010882240**; conservative reserved exposure **$0.088608906**; working ceiling $0.20; total allocation $0.25; $0.05 reserve untouched. The eighth allowed request was unnecessary. The retry replays the journaled first response locally and dispatches only the second physical request; local replay is not billed or counted as a new call. Canonical request numbers are 1952–1958.

All responses confirm Wafer serving `deepseek/deepseek-v4.1-flash-1017`. Actual route prices verified before dispatch: $0.036/M uncached input tokens, $0.500/M output, $0.010/M cache-read input; configured ceilings remain $0.038/M and $0.500/M. No request fee was allowed. Requests use temperature 0, disabled reasoning, JSON response contract, maximum 8,192 output tokens, 1,048,576 context ceiling, 512,000 request-byte ceiling and 120-second deadline. No model/provider/pricing configuration changed.

CONTROL precedes CANDIDATE in each pair. The candidate received substantial automatic cache hits, so raw cost/latency differences are **not a controlled efficiency estimate**. No cache discount was assumed for budget reservations. Per-response raw usage, cache counts and provider cost details are retained in the canonical response artifacts and [MODEL_SELECTION_AND_USAGE.json](./MODEL_SELECTION_AND_USAGE.json).

## Comparison boundary and provenance

Both arms use identical authenticated ROUND2D A retrieval packets: 50 for q222, 66 for q243 and 108 for q133. All 224 packet occurrences matched original frozen native index text, document/page and source hashes; missing section hashes were checked against the indexed document parent. The source PDFs and frozen index hash also match prior preservation receipts. Saved native controls are genuine historical outputs with verified original-file hashes.

The candidate additionally receives one 11,850-byte rendered geometry augmentation for q222 (51 packets total). There are no geometry additions for q243 or q133; their first request prompts are identical across arms. Geometry is prepared deterministically from the common A context before the paired proof-head calls so this diagnostic isolates the completed source-binding path. It does not rerun or simulate live A retrieval, and it does not claim that the full on-demand end-to-end pipeline was measured. The adapter's own bounded page/packet/byte checks and the unchanged complete request guard apply; full first request bodies and hashes are frozen in [first_requests/](./first_requests/).

Experimental policies validate the current code's actual dependencies: controlled_experiment=True, source_span_selection=True, question_page_recovery=True, operand_query_fallback=True, scope_operand_selection=False, evidence_complete_selection=False in both. CONTROL has table_geometry_adapter=False and source_operand_verification=False; CANDIDATE enables exactly those two. The proof system/prompt builder, question text, source contract, model, decoding, context budget, numeric executor and serializer are shared. Candidate's verifier rejects unsupported proofs rather than accepting a native fallback, as required by the existing implementation.

This is real fresh proof-head inference on frozen A retrieval. It is not fresh native generation, retrieval, model planning or a 317-question run. Detailed provenance is in [A_PROVENANCE.json](./A_PROVENANCE.json), [SOURCE_HASHES_BEFORE.json](./SOURCE_HASHES_BEFORE.json), [authorization.json](./authorization.json) and [prediction_freeze.json](./prediction_freeze.json).

## Budget and preservation

Preflight verified a $3.358820455 account balance, $0.254160226 submission-held liabilities, $0.162631 historical uncertainty and $0.60 historical reserves. Available after those holds was $2.342029229. The canonical development ledger had $1.024999800 remaining, no failed or reserved entries and sufficient call capacity. Old B/C scope was not reopened: this pilot has a separate authorization and new tags, appended through the same canonical durable request journal and lock.

Final account balance is $3.347938215; its $0.010882240 decrease exactly matches all seven billed usage receipts. All historical canonical ledger entries and legacy records are unchanged; seven new completed entries are appended. Submission allocation accounting is unchanged. No new uncertain liability exists.

All production source/configuration hashes, active policy, original index, Score.py, 0.843 baseline CSV and all 317 checkpoints are preserved. Every active experimental flag remains OFF. No source cleanup/refactor, git add/commit/push/reset/clean, Kaggle submission, reindexing or model download occurred. Only new pilot scripts/results were created. See [PRESERVATION_RESULT.json](./PRESERVATION_RESULT.json).

## Decision

**Proceed to a separately authorized small validation step; do not activate production.** This pilot repairs one exposed target without regressions in two exposed safeguards. It cannot establish independent generalization or justify a 317-question rerun.

See [NEXT_DECISION.md](./NEXT_DECISION.md) for the next validation and unified integration plan.
