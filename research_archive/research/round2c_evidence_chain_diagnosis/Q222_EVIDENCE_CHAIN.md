# q222: source/model mismatch before arithmetic

## Authorized diagnostic, not validation

Question: “How many times greater are the reported training emissions of Google's
Gemma2 than those reported for BLOOM?” q222 is an already exposed permitted
development question. Its split was checked against the64 locked development and
49 frozen validation IDs before label fields were read. Gold evidence below is
an analytical oracle only; neither document IDs nor values enter a proposed query
generator. CrossPaper=0, Table=1, Math=1 in the permitted row: this is **not a
demonstrated multi-document bridge-fact problem**.

Source receipts: [Q222_SOURCE_RECEIPTS.json](./Q222_SOURCE_RECEIPTS.json).

## Verified required chain

| Item | Exact source association |
|---|---|
| Document | gao2025; GAO-25-107172; pinned PDF SHA256 `b9f2d340332db8ad0dcfb12ba3b3605a8801800c06df9dde51123e261bdbd2d8` |
| Location | Original PDF physical page21, printed report page13; native `gao2025:sec21:p44` |
| Header | Table1: reported energy consumption and carbon emissions for training selected generative AI models; column metric tons carbon dioxide equivalent(tCO2e) |
| Numerator | Developing company Google; model **Gemma2**; release August2024; **1,247.61 tCO2e** |
| Denominator | BigScience; **BLOOM176B**; July2022; **50.5a tCO2e** |
| Footnote a | All processes from equipment manufacturing through energy-based operational consumption |
| Footnote b | Google does not break consumption data among Gemma2 **2B/9B/27B** and does not release energy consumption data |
| Operation | Ratio of the two **reported** quantities, not a claim of matched lifecycle-normalized experiments |

The full original table and notes exist in the native paragraph. Its embedding
was actually fetched:1024 dimensions, finite, norm1.0. No absent PDF/embedding or
corrupt index is established. `answer_unit=multiplier` is a format hint, not proof
of source units or a license to substitute model versions.

Oracle `Decimal('1247.61')/Decimal('50.5') = 24.7051485…`, within the permitted
[24.21,25.2] label. This proves the simple operation is possible **given** the
correct operands; it is not an autonomously generated new answer.

## What the actual paid B/C records did

Both first proofs selected Luccioni native page11 text using structured cell
coordinates where no structured table packet existed. The evaluator rejected
“Invalid structured table cell reference.” The recovery callback then repaired
the geometry by extracting the original Luccioni PDF page11 table with PyMuPDF.

Both second proofs successfully bound:

- row3,column3: BLOOM, **30 tCO2e**, energy520MWh;
- row6,column3: **Gemma 2B + 9B**, Google, **131 tCO2e**;
- original header “GHG Emissions(tCO2e)”, original cell/row/header boxes and spans.

These are physically valid transcription/geometry receipts from the wrong
scientific operand set. “Gemma 2B + 9B” is not evidence that the row means the
question's **Gemma2 generation and its three-model reporting group**. The BLOOM
30 denominator is not the Gao50.5 all-processes quantity. The exact outer
reporting boundary of131 is not independently established merely from that table.
Do not characterize every Luccioni number as inherently wrong; it is the
substitution in this question's chain that is wrong.

Both responses compute131/30=4.366666… correctly and serialize luccioni2025c
correctly. Correct used-fact provenance is **not** correct required-source recall:
used-fact citation provenance1; required-source citation recall0. No dropped
source-ID serializer bug or mathematical error was found.

C records unresolved Gemma2 role0; BLOOM role1 remains covered. This diagnostic
does not gate the scientific evaluator. C adds0 complement packets versus B6,
but both keep the same wrong table in their base context and accept model-assessed
scope rationales. Therefore both answers remain identical and incorrect.

## Stage evidence: historical facts versus new observations

| Stage | Historical/pilot | New offline observation |
|---|---|---|
| Corpus/index | Correct Gao paragraph verified | Same frozen source/hash/vector verified |
| Original initial candidates | **UNKNOWN**, not durably logged | Not reconstructed as historical facts |
| Original dedup/rerank | **UNKNOWN** | Existing code inspected; no causal historical attribution |
| Saved native/final context | Gao absent;0/1 required documents,0/2 required operands | Whole-question replay also omits Gao |
| Existing pilot recovery query | Empty proof plan falls back to the entire question | Whole-question and combined entity/metric dense query each give0 Gao hits |
| Two question-only probes | Not the historical query list | `Google Gemma2`; `BLOOM training emissions`: Gao sentence at raw rank14 |
| Native parent expansion | Gao not in saved pilot contexts | Sentence `s279` is a **footnote only**, not both operands; its parent p44 contains the complete table |
| Scientific final packing/output | Both wrong131/30 | No new LLM response or deployed bounded-packing success |

[LOCATOR_PROBE_RESULTS.json](./LOCATOR_PROBE_RESULTS.json) records30 raw matches,
60 expanded contexts. The raw sentence contains only Google's lack of consumption
breakdown: document All-Recall1, answer-passage All-Recall0, operand completeness0/2.
After parent expansion: document All-Recall1, passage All-Recall1, available operands
2/2. The table parent is expanded position40, not a top-six passage.

Existing sparse document locator also finds Gao rank2 for “Gemma2”/“Google Gemma2”,
rank1 for the combined entity/metric query. Native FTS reports an index but returns
no Gemma2 hits; this does not establish that every FTS record is absent. The sparse
chunk has no verified native offset/page mapping and must remain a **document
locator**, not fabricated source coordinates. No reindexing is justified now.

## Earliest confirmed failure

Historically: **correct required document absent by saved native context**, then
incorrect semantic operand/source binding. We cannot choose initial retrieval
versus reranking as the original earliest loss. In the new controlled replay:
the whole-question **candidate retrieval** misses Gao, while independent named
operand queries retrieve it and existing parent expansion exposes its operands.
This supports a bounded retrieval fallback experiment, not a proven production fix.
