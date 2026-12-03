# Localized CP evidence review and position-only diagnostic

No paid inference. The 156-request position/truncation experiment is not authorized and its artifacts remain exploratory. The pre-review exclusion rule was frozen at SHA-256 `09e364db90fbb4d08e497915faca972a7f561e9bc278c0f691f6dd890df8e316` before this review. We did not consult gold to exclude anything. Prior model outcomes and failure analyses were known, so annotation carries substantial hindsight and is not gold-blind independent annotation.

## Reduced context: preservation not established

The review sampled question-relevant source claims, operand values, competing scopes and marked recovery passages. The full wire contains hundreds of blocks, many long or only partially inspected. We cannot certify that every remaining block lacks relevant qualifiers, alternatives or relationships. The rule requires uncertain blocks to stay; consequently no off-topic exclusion has been individually justified, no reduced request has been frozen, and token reduction is 0% for every question, below the 20% gate. The retained set below is the unchanged original wire context, not a proposed treatment.

| Question | Full blocks retained | Removed | Proxy token reduction | Reviewed protected-block coverage | Status |
|---|---:|---:|---:|---:|---|
| q052 | 88/88 | 0 | 0% | 6/6 | preservation not established |
| q029 | 103/103 | 0 | 0% | 13/13 | preservation not established |
| q183 | 63/63 | 0 | 0% | 6/6 | preservation not established |
| q004 | 68/68 | 0 | 0% | 13/13 | preservation not established |

Protected-block coverage counts only the blocks enumerated in the localized claim review; it is not proof that the entire relevant evidence set was identified. Every retained block has a source ID, original ordinal, SHA-256 and a recorded retention reason in LOCAL_CLAIM_AND_BLOCK_AUDIT.json. No removals are claimed. Earlier block inventory has incomplete C2/B5 provenance, so those paths are kept intact rather than treated as proven individually classified.

The review found: q052's Luccioni prose reports an upper range and mean of 2.9 kWh per 1,000 inferences, with child descent retained. q183's Luccioni block also includes the 2.907 table mean and a 2.9 prose representation; retain both and do not presume one form is intrinsically correct for every wording. q029 has the reported 3.1 L/kWh U.S. electricity consumption and AWS global 0.18 L/kWh, plus a separately scoped U.S.-level 0.14 L/kWh WUE. These describe different populations and measurements and are not interchangeable. q004 retains the reported “over 40x” wording and original-search/source context; its historical regression remains unwaived. Exact block ordinals for these and marked recovery evidence are in the audit. This is not a complete claim-level semantic audit of all blocks.

No second independent annotator was available within this offline, zero-paid-call task; there is no agreement statistic. The existing exposed prior annotations are not a blinded second opinion. Any future independent review must receive original question and wire blocks without gold, outputs, or these annotations, and must adjudicate disagreement before claiming evidence-preserving reduction.

## Position-only diagnostic

Four separate candidate bodies reorder source-tagged blocks with fixed seed `wattbot-local-position-v1`, separately inside each original placement segment. The multiset of exact source blocks, their contents, origin labels, question, system and native output instructions, cue, model and all non-message settings are preserved. No block or untagged context is deleted; the absolute positions of blocks intentionally change. The hash inventory and candidate wire bodies are archived. One automated test reconstructed all four candidate user messages byte-for-byte, checked the segment-preserving block permutation and immutable configuration, and verified hashes. The test does not prove the model will interpret reordered context identically or establish token limits.

Preregister three independent samples for each question (12 requests), never infer outcomes before dispatch. Report each question's k/3 position-only accuracy against k/5 saved full-context responses, response-level answers and citations, scorer F1 and source-grounded support; distinguish source/interpretation ambiguity and historical stochasticity. The samples are small and historically reused full-context calls may differ in provider metadata, so report uncertainty and do not infer a causal effect from one flip. q004 is a mandatory preservation control, q183 a numerical precision control; q052 and q029 are targets. Results are exposed-development diagnostics and cannot promote the backbone.

## Budget

Last-verified pricing is $0.036/M input and $0.50/M billed output. Historical per-question billed prompt and completion-token means are used; output includes reasoning. The reorder-only empirical estimate is $0.017166312 for 12 requests; plus 10% is $0.0188829432. The sequential peak planning formula is **$0.178646064 committed + $0.041844736 one conservative reservation + $0.0188829432 buffered expected spend = $0.2393737432**. Existing $0.235 cap is below that planning estimate. The committed amount includes the q057 $0.008842312 liability exactly once. The old cap is not authorization for this pilot. Maintain the conservative reservation, no retries, and no request-count cuts; settle sequentially and stop before the next reservation breaches the separately authorized cap. Measure provider-billed prompt/completion/reasoning tokens after the first request and update the estimate, not the safety reservation. Verify prices, endpoint and context limits before any authorization. Local tokenizer proxy has a documented regex warning and is not provider token accounting.

| QID | Estimated input / request | Estimated billed output / request | Three-call estimate | Canonical request SHA-256 |
|---|---:|---:|---:|---|
| q052 | 32386 | 470.8 | $0.004204 | `795ccbe01b348b9feef36058e4e0ba39c0f4603872b8019b4a3ba0dce8b88820` |
| q029 | 41854 | 576.4 | $0.005385 | `87a97d6a74fe6f7585a35c60057341df0148d1891212413c8251e86504fd980b` |
| q183 | 26035 | 360.8 | $0.003353 | `41cae34bff6fe8576b9bb8eeaf59bbed5901c1ea2f588734a0538127fde21220` |
| q004 | 29089 | 722.0 | $0.004225 | `15f13b12883a9c1bafeda89c87466ddfb2974f7888d81a1d5102d8f47cd0de3b` |

Artifacts SHA-256:

- `EXCLUSION_RULE_FROZEN.md`: `09e364db90fbb4d08e497915faca972a7f561e9bc278c0f691f6dd890df8e316`
- `LOCAL_CLAIM_AND_BLOCK_AUDIT.json`: `cfd785ee697e85286ed2bf3a56a82d169930de2693286a411ca50f78f4e734b1`
- `POSITION_ONLY_CANDIDATES.jsonl.gz`: `661f995704fa5673ba23d989234c41923dbb952836935475a4f37f92defa132c`
- `POSITION_ONLY_SCHEDULE.json`: `85f539943417995a073f0d67faf52a399aee5f23b0046e4b968cd5f597de1d3a`
- `POSITION_ONLY_BUDGET.json`: `7b17e58367af20feeaa7892e03f378490e8f625d4d4eb53c7639cfa92488df6e`
- `prepare_position_only.py`: `217aefb95b0c2240eac491fc24d623703ffe410cc7c854e430b2072a7655bd42`
