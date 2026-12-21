# WattBot gap analysis against verified upstream mechanisms

## What is being compared

The historical Phase C **artifact** is
`outputs/phase_b/phase_c_live_v1`: official 0.845454545 on 11 repeatedly examined
development questions, nine correct. It is diagnostic evidence, not an unbiased
estimate of performance. Phase D's later 0.913636 saved-response replay is neither
a paid run nor a Kaggle result. Neither result justifies a Top-1 forecast.

The current working tree also contains an older Phase-3 CLI and separate Phase-2
neural retrieval modules. They must not be conflated with the executed Phase C
path. Current source hashes/symbols are in LOCAL_SOURCE_MAP.json. Repository HEAD
is `fc986c19a2c3853b58e331f41a86af065518977c`, but several relevant files are
untracked. Artifact configuration hashes, current working files and model/provider
receipts are different provenance layers.

## 1. Components worth keeping for evidence, not sunk cost

**Provenance and parsing controls.** `wattbot/parsing.py:24–184` validates parser
API/config, retains pages, boxes, source PDF hashes, heading paths and extraction
warnings, with page-level caching. `chunking.py:37–76` keeps tables atomic and
retains source boxes/captions. This is a better starting point than replacing it
with Benson's flattened word windows or APEX's provenance-free text strings.
Replacement is justified selectively where a visual/page audit shows failure.

**Available neural infrastructure.** `dense.py:33–166`,
`neural_retrieval.py:14–99`, `fusion.py:7–49` and `reranking.py:14–84` already
implement normalized BGE vectors, RRF, source anchors and cross-encoder windows.
The existing BGE index manifest records 14,184 windows, 384 dimensions, a pinned
model revision and approximately 105 MB including metadata/shards. This is a real
artifact, not a proposed embedding download. However, Phase C invokes BM25 through
`experiments/phase_b/integration.py:49–57`; it does **not** use that hybrid path.

**Operational traceability.** `phase_b/live.py:29–183` and
`transport.py:12–79` provide atomic writes, durable request reservations, resume
guards, bounded requests, token limits and raw usage/cost capture. Preserve these
ideas; frameworks' tool timeouts or JSON caches are not automatic substitutes.
The q156 support-list crash and offline recovery show why schemas and raw replies
must be retained independently of successful normalization.

**Known-ID and clean-abstention handling.** The Phase B adapter removes invented
IDs and avoids fallback citations. These deterministic checks are preferable to
Benson's fallback-to-top-document behavior. They remain syntax/provenance checks,
not proof that the cited paper supports the selected value.

## 2. Superficial implementations and their consequences

| Current behavior | What it establishes | What it does not establish | Score exposure |
|---|---|---|---|
| `context.gold_present` in older Phase-3 records | Gold paper IDs were included | Relevant row/figure/operand was sent | Value 75%, citations 20% |
| Top-five papers, two chunks each | A deterministic lexical shortlist | A two-source question's complete evidence | Value and citation recall |
| Scope instructions in prompt | The model is asked to check scope | Every population/year/geography matches | Value; NA errors |
| AI-dedicated regex guard | A narrow phrase can be required in a quote | General scope entailment or valid statistic provenance | Value; false abstention |
| Caption-nearest-table expansion | Some adjacent metadata links are followed | Correct table identity, cross-page continuation, linked footnotes | Value |
| Bare-number/type normalization | Submission formatting improves | Source scale, arithmetic or scientific interpretation is correct | Value |
| Valid ref IDs | IDs occur in supplied documents | Each claim or operand is supported there | Citation F1 and value |
| More context on retry | Additional material is available | Missing evidence was actually recovered | Cost, distraction, NA |

Phase D adds useful source-span magnitude conversion and two-query heuristics,
but is isolated from the baseline live runner. Its claim-relevance function is
still a domain-specific lexical heuristic, not an evidence verifier. Keeping the
original ten passages also keeps their distractors. No such component should be
promoted solely because the two known failures look better offline.

## 3. Evidence representations: measured contents versus actual preservation

`data/processed/statistics.json` records 122 documents, 2,336 pages, 3,638 sections
and 10,765 chunks: 529 table blocks, 724 figure chunks and 548 math chunks.
Only 305 of the 529 table blocks have attached captions. There are 153 oversized
chunks. Counts show extraction coverage by labels, not faithful recovery of all
cells, axes, equations or numerical facts.

The parser uses OCR=False, drops empty extracted block text, and removes headers/
footers. Image-only pages and vector figures can therefore be missing from the
text index. Figure/math labels are text representations; Phase C sends only text
to a text chat payload. It has no page-image/crop route to read chart values or
inspect an equation graphically. Rendering a retained PDF later can recover such
evidence, but retrieval of an empty/unrepresented figure will first need a page/
caption anchor or a visual index.

Table chunking retains the extracted Markdown atomically; it cannot repair
misparsed multi-level headers, merged cells, units in footnotes or a table split
across pages. Caption linkage is nearest same-section/page adjacency, not an
explicit table/caption graph. The q104 failure was evidence selection, not absence
of the parsed table; other table errors could genuinely require reparsing.

`neural_context.py:17–71` repeats table headers for row windows, but overlong rows
fall back to token windows. The comment says this is explicitly marked; the
returned window has no separate overlong-row flag, only ordinary offsets/row_range.
`reranking.py:55–82` truncates long queries to 96 tokens and logs overlength pairs;
critical scope clauses may disappear. An adapter must not rerank selected_text
but silently send a different full `text` field to the generator.

**Irreversible loss is relative to the representation.** Original PDFs still
exist, so the corpus is not globally irrecoverable. Missing chart pixels, OCR,
layout/header relationships and removed text cannot be recovered from the flat
BM25 chunks alone. Rebuild only the affected representations from the retained
PDFs, with versioned IDs and parent links; do not call neighbor expansion a parser
repair.

## 4. Missing end-to-end scientific reasoning contract

No current live component builds an explicit list of required evidence slots,
assigns retrieved spans to all slots, and prohibits a calculation when one
operand is absent. No general contradiction/scope resolver distinguishes a
reported facility measurement from an industry-average estimate or an AI-specific
population from all facilities. A larger top-k cannot establish those predicates.

Phase B `normalize:79–127` verifies support strings for specific scale checks,
but a plain numeric answer can pass without a verified supporting quote. Its
scientific arithmetic remains a model-produced explanation. The AI-dedicated
guard checks wording, not the statistical population behind the number. Multiple
citations surviving cleanup does not prove both contributed a valid operand.

Phase D `source_quantities:19–57` is a stricter, auditable scalar/magnitude
mechanism. It is not a general dimensional calculator: no row/column extraction,
percentage-point versus percent reasoning, arbitrary unit algebra, denominator
validation or full scientific qualifier matching. Equal mantissas in two facts
can still be semantically ambiguous. Its provenance record is a useful seed for
the proposed typed Quantity evidence object, not a finished numeric subsystem.

## 5. Silent errors in normalization and verification

- Current `wattbot/generation.py:79–144` defaults unparseable/missing values to
  `is_blank` and strips unit words. This can hide a format error or remove scale
  information without applying the multiplier. Phase C's strict response checks
  protect its normal route; the generic parser remains unsafe for reuse elsewhere.
- Benson's float parsing and three-significant-figure vote buckets are not an
  official-tolerance equivalence relation. For example, 13.02 and 13 can fall in
  the same vote group while differing by more than 0.1%. Preserve Decimal precision
  through verified arithmetic; round only when the question/source requires it.
- No free numeric interval should be generated merely to cover uncertainty.
  Official bracket ranges and required pairs have different semantics. Respect
  question type and source uncertainty; do not turn disagreement into a range
  without justification.
- A citation cleaner can retain a syntactically valid but irrelevant citation;
  an entailment model can agree with the same mistaken generator. Both need
  evidence-span tests and independent error labels.
- Blank API failures must stay distinct from scientifically justified abstention.
  Raw responses, normalization failures and official-scoring-ready predictions
  need separate states.

## 6. Evaluation and software-state gaps

The ten-question Phase-2 report records high document recall for BM25+MiniLM and
roughly 14.5-second median retrieval latency; this is a small retrieval pilot,
not evidence of better official answer score or scalable GPU timing. Many useful
modules exist without being evaluated in the executed Phase C answer pipeline.

Historical tests cannot currently give a clean all-repository green signal:
`phase3.py` imports missing `wattbot.upstream`, and older preservation assertions
predate later authorized source changes. This is documented state drift, not a
reason to rewrite scorer/indexes or update hashes to hide differences. Separate
immutable historical manifests from current release acceptance manifests.

No general claim-level evidence coverage benchmark, calibrated answerability
evaluation or independent fresh official comparison supports architecture choice
yet. The 64-question locked development manifest created for this audit addresses
the next decision, not the entire generalization problem. It is disjoint from
identified previously exposed questions; previous retrieval exposure cannot be
certified absent.

## Priority by score weight

First reduce missing/misinterpreted evidence for the **75% value** component:
hybrid slot-aware retrieval, preserved table/visual evidence and verified operands.
Then improve the **20% citation** component by selecting the minimal sufficient
source set from the proof, not from document popularity or citation syntax. Treat
**5% clean abstention** jointly with value correctness on NA: wrong answers to
NA also lose the high-weight value component. Use the exact unchanged Score.py
expected utility, not CRAG's negative-score refusal rules or an arbitrary universal
confidence threshold.
