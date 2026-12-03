# Targeted integration: contextualized Li promotion and localization

The [targeted promotion report](../../evidence_aware_promotion_20261130/TARGETED_PROMOTION_REPORT.md) is integrated into the existing [hierarchical localization work](../GROUP_PROMOTION_REPORT.md). This is an extension, not a repeated attribution audit. Two new q029 diagnostic bodies, LD and LDW, were constructed and passed the unchanged strict parser. Their downstream outcomes are unmeasured. No paid calls, additional Qwen inference, model downloads, parser relaxation or production changes occurred.

## q029: what is authenticated and what is not

The frozen request contains intact Li definition/qualifier block **61** and structured Li table block **99**. Their exact bytes are authenticated against the frozen request and prior whole-block score bindings. The locally stored `li2025b.pdf` matches the pre-existing parse-manifest SHA-256. Its physical page 4 explicitly defines the electricity water intensity factor **EWIF** and discusses hydropower accounting; physical page 5 labels the table's off-site EWIF column and contains the U.S.-average **3.142** value. These anchors independently establish a **source-level measurement-definition relationship**, not merely a shared document ID. The table grid is an intact existing block with header and cells; block 61 remains intact.

The final-wire observer has **no producer-authenticated parent, node or multi-block atomic-group binding** between occurrences 61 and 99. They are not literal parent/child blocks, and the existing contiguous atomic-group facility cannot authenticate a group spanning the intervening occurrences. We therefore do not declare a runtime atomic group or an automatically discoverable relationship. LD/LDW are explicitly **case-specific manual co-promotions** of two individually bounded, source-verified blocks. No block was split or reserialized. Cross-block dependency closure remains unverified; structural validity here is not production certification. The existing literal 60→61 parent link is a separate wire-containment observation, not a 61→99 producer relationship.

## Validated requests and collateral movement

A, L, W and LW are reused exactly from the [targeted counterfactual bundle](../../evidence_aware_promotion_20261130/COUNTERFACTUAL_REQUESTS.jsonl.gz). LD and LDW are in [LD_LDW_REQUESTS.jsonl.gz](LD_LDW_REQUESTS.jsonl.gz); full hashes, positions, source anchors and checks are in [localization and integrity](LOCALIZATION_AND_INTEGRITY.json). Positions below are one-based main-block positions.

| Arm | Actively moved original occurrences, in promoted order | Li table 99 / definition 61 / AWS short 3 | Table–definition / table–AWS distance | Kendall inversions; D_token proxy |
|---|---|---|---:|---|
| A | none | 99 / 61 / 3 | 38 / 96 | 0; 0 |
| L | 99 | 1 / 62 / 4 | 61 / 3 | 98; .227630 |
| W | 3 | 99 / 61 / 1 | 38 / 98 | 2; .000087 |
| LW | 99, 3 | 1 / 62 / 2 | 61 / 1 | 100; .227630 |
| LD | 99, 61 | 1 / 2 / 5 | 1 / 4 | 158; .253591 |
| LDW | 99, 3, 61 | 1 / 3 / 2 | 2 / 1 | 159; .253485 |

LDW holds the table and AWS short operand at the same positions as LW (1 and 2), while moving the intact definition/qualifier block 61 from position 62 to 3. The blocks originally between AWS and 61 shift by one position, and the original short Li prose block 60 shifts 61→62; other collateral positions are in the JSON. Thus LW versus LDW tests adding a whole source-context block and necessarily changes intervening positions. It is not an isolated causal test of a sentence, definition or qualifier. LD holds the table at L's position 1 but shifts the AWS short block from position 4 to 5 as block 61 moves forward.

Both new requests preserve exact source blocks and multiplicity, source-tag syntax, separator slots, instruction and supplemental bytes, system message, model/generation/provider configuration, and non-promoted relative order. Both reparse with the existing strict `_parse_main`; table and visual serialization remain inside their original blocks. Each is 172,745 wire bytes and approximately 41,824 locally tokenized message-content tokens plus 8,192 output tokens, within existing offline guards; provider-side framing is not attested by this local count. D_token uses the earlier blockwise regex-token proxy, not the native provider tokenizer. Two focused integration tests passed. The existing q150 full-ordering fail-closed behavior is unchanged.

Exact-hash research cache search found no saved LD or LDW request/response; [cache check](CACHE_CHECK.json) lists the searched scope. Neither arm has a downstream score. Existing A outputs are reusable only as historical observations for the identical full request; they are not prospective matched samples for LD or LDW.

## q025: fine units retain the measurement distinction

The short Luccioni occurrence **1** states that the companies accounted for almost 30% of corporate **PPAs**; its longer wire-literal parent is occurrence 2. Wu occurrence **15** states that the companies accounted for 30% of cumulative corporate renewable-energy **capacity**; its longer literal parent is occurrence 16. The relevant targeted spans are authenticated in the prior [source-passage audit](../../e5_answer_conditioned_citation_audit_20261128/TARGETED_PASSAGE_AUTHENTICATION.json); all four source PDF hashes also match the parse manifest. Both short occurrences retain the nouns and scope needed for a reader to see the difference, without using the numerical answer alone. Literal-parent relations are wire-containment observations, not producer-authenticated parent IDs.

These four emitted blocks were each scored independently in the existing Qwen cache: Luccioni short/long **+2.141501/+1.359544**, Wu short/long **+1.426009/+0.431128**. These are their own whole-emitted-unit scores, not sub-block scores inferred from parents. Both short units rank highly; the ranks do not prove answer entailment or a deployable measurement-compatibility classifier. The source-grounded distinction is specific diagnostic evidence, not a source-ID exclusion rule. The exact cached factorial A/C results remain as reported previously; C-minus-Wu equals A in the full request and requires no inference. It does not isolate the effect of Wu from C's other positional changes.

## q004: source-native localization and score limitation

In frozen Strubell occurrence **39**, the literal NAS P100 row is locatable at block character offsets **320–382**, its table header at **22–84**, and Table 3 caption at **466–541**. The original row and header were checked against physical page 4 of the hash-verified `strubell2019.pdf`. The row's **626,155 lb CO2e** value can therefore be localized with the header and units in the same intact block. This is an authenticated source/offset observation; the frozen wire still does not expose a producer-authenticated row object or row-to-header dependency receipt.

The existing whole-block Qwen score is **−1.016908**. An earlier independently computed, reconstructed NAS-row probe scored **−1.308416**, but its exact probe text is not a contiguous substring of the frozen block; it cannot be treated as a score of the newly localized literal row. No fine-grained score was derived or newly computed. Fine localization alone has not solved the scorer's low ranking or established a safe promotion rule. q004's historical regression remains unwaived.

## One recommended next experiment

If separately authorized, compare **LW versus LDW on q029**, two interleaved native M1 samples per arm: four new calls. This is narrower than the previously proposed eight-call A/L/W/LW experiment, which was **not dispatched**. The shared table and AWS positions focus the contrast on including block 61, with the unavoidable collateral movement disclosed above. The existing exact A observations may be shown as a historical, non-prospectively-matched reference. Two samples per arm provide only a directional native diagnostic and cannot establish a full E5 outcome or generalization; do not add calls automatically.

Using the six-call historical q029 screen mean $0.001060792, expected incremental cost is about **$0.004243**, not a guarantee. Starting commitment remains **$0.299816644**, including q057's $0.008842312 liability exactly once. The $0.350 cap leaves $0.050183356. Retain the existing $0.041844736 sequential full-context reservation; at the historical mean, expected peak before the fourth reservation is approximately $0.344844. Stop on a reservation breach, uncertain response, endpoint/price mismatch or structural failure; no retry or automatic cap increase. This is a recommendation only, not authorization or dispatch.

Frozen CP and Exact Adaptive E5, historical artifacts and failed gates remain unchanged. The q150 fail-closed status remains intact. No protected questions or Stage 19 were accessed.
