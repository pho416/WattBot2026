# Step 2 chunked extraction probe

**Verdict: STOP_CHUNKED_EXTRACTION for V2-F as tested.** q029 was not recovered; five of seven questions fell back to Original CP, so those successes do not establish filtered Map–Reduce performance. This does not establish failure of V2-A, which received no paid Reduce calls, or of every chunked-reading approach. No production promotion or further experiment is authorized by this result.

## Phase A and dispatch gate

The isolated chunker now packs complete source/region groups into 5,000-proxy-token bins, retaining conservatively whole table-marked source groups; there are 353 chunks across 59 questions, 41 across this probe. Thirty-six chunks exceed target; they are retained rather than truncated. Median is 6 and maximum 10 per question. The 59-context occurrence coverage dry run passed, including q150, and seven focused tests passed. The 41 + 7 call-count gate passed; expected spend plus one $0.041844736 reservation was $0.542212764 against $0.580. Starting spend was reconciled to $0.469280512, including q057 exactly once. Actual and estimated completion costs differ.

V2-F inserts validated cards and their original blocks, with failed chunks retained verbatim. V2-A adds a bounded, untrusted card registry while preserving original evidence and order; it falls back if the registry or serialized request exceeds its bounds. A synthetic test demonstrates that valid but incomplete extraction can omit evidence in V2-F, while V2-A retains it; failed-chunk recovery does not fix omissions from successful chunks. Neither variant was proven semantically complete. The bounded neighbor rule is heuristic where dependency metadata is absent, and cannot certify unmarked cross-source tables or future multimodal attachment bindings. The prompt contains no named diagnostic-specific entities. The strict parser, E5, and production code were not modified.

Before dispatch the pinned live endpoint passed pricing/routing checks. The original reservation is $0.036/million × 1,048,576 input tokens + $0.50/million × 8,192 output tokens = $0.041844736. Map and Reduce wire sizes were checked below 256,000 bytes and the fixed generation configuration and model were checked before each call. This is a conservative reservation under the authenticated provider limits, not a prediction of actual spend.

## Official results

Historical E5 is a different sampling budget and chronology; these are exploratory single-sample observations, not matched-budget superiority claims. The JSON contains historical single-sample S1/S2 records and exact citations wherever available. P/R/F1 are official citation metrics.

| Question | Map chunks | Nonempty / empty / invalid | Final path | Answer | Score | Citation P/R/F1 | Historical E5 answer / score | Proxy compression |
|---|---:|---:|---|---|---:|---|---|---:|
| q029 | 7 | 1/3/3 | V2-F | 10 | 0.150 | 0.500/0.500/0.500 | 10 / 0.150 | 47.7% |
| q252 | 6 | 0/2/4 | A fallback | 4 | 0.933 | 0.500/1.000/0.667 | 4 / 0.933 | 0.0% |
| q025 | 3 | 0/2/1 | A fallback | 30 | 1.000 | 1.000/1.000/1.000 | 30 / 0.933 | 0.0% |
| q052 | 7 | 1/2/4 | V2-F | 2.9 | 1.000 | 1.000/1.000/1.000 | 2.907 / 0.250 | 26.6% |
| q183 | 6 | 0/1/5 | A fallback | 2.907 | 1.000 | 1.000/1.000/1.000 | 2.907 / 1.000 | 0.0% |
| q009 | 5 | 0/1/4 | A fallback | [117,129] | 0.050 | 0.000/0.000/0.000 | [117,129] / 0.050 | 0.0% |
| q061 | 7 | 0/1/6 | A fallback | is_blank | 1.000 | 1.000/1.000/1.000 | is_blank / 1.000 | 0.0% |

Only q029 and q052 used V2-F; q252, q025, q183, q009 and q061 used Original CP fallback. Thus q052's scorer-accepted answer is an observed filtered-context result, but q183's correct value cannot establish V2-F paired preservation. q025's clean citation and q252/q061 preservation are fallback outcomes, not Map–Reduce recoveries. No claim about E5 performance is supported.

## Map recall and failure attribution

Across 41 Map outputs, 2 were valid nonempty, 12 valid empty, and 27 failed validation. Valid empty does not prove absence; valid nonempty does not prove completeness. q029's only validated card concerns the competing 1.8 value; a raw output contained 3.1 but its card failed exact field authentication, and that failed chunk was retained. The filtered answer was 10. This points to a combination of validation/representation loss and subsequent selection, not an isolated proof of one cause. q052's only validated card contains 2.9; raw output also mentioned 2.907 but failed validation. q183 raw output mentioned 2.907 but failed validation and fell back. q025 raw output included 30 in a rejected card; q252 raw output contained a 4 but relevant card authentication failed; no valid cards were retained in either case. q009 raw output named a relevant source but its card failed qualifier authentication; no complementary-operand cards were validated. q061 had no validated nonempty cards and fell back. These checks examine saved artifacts retrospectively and are not gold-guided runtime decisions. A raw number occurrence alone is not proof of correct source/measurement binding.

The 27 invalid chunks include ungrounded quotes and fields not exactly present in their quoted evidence; raw outputs, validation reasons and all original request bodies are in the ledger. These are evidence-authentication failures, not provider failures. No transport failures, budget interruptions, retries or unsupported multimodal inputs occurred. Semantic omissions remain unmeasurable from parsing status alone.

## Costs and limitations

41 Map calls cost $0.050031116 (mean $0.001220271); two filtered Reduce calls cost $0.001978784; five full-context fallbacks cost $0.007037024. Total incremental spend is $0.059046924; cumulative committed is **$0.528327436**. All 48 settled with no reservation breach. Full-59 extrapolation using the observed averages is $0.674 for 353 Maps plus 189 Reduce calls, or $0.811 with 295 Reduce calls, excluding controls and other infrastructure. The 189 figure is historical E5 consumption, not a prediction, and the seven-question mixture includes fallback requests. Individual request latencies were not instrumented and cannot be reconstructed reliably; latency scaling is therefore unmeasured.
