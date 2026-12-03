# Accuracy-first architecture for WattBot 2026

Decision date: 13 November 2026. **Recommendation: a hybrid built on the existing
WattBot evidence and execution infrastructure, integrating selected verified
upstream mechanisms through explicit adapters.** This is a proposed design, not
an implemented system or a claim of improved accuracy. Stop for review before
implementation, inference, model acquisition or index changes.

## Evidence and decision boundary

The completed [upstream audit](./UPSTREAM_CODE_AUDIT.md),
[capability matrix](./RAG_CAPABILITY_MATRIX.md) and
[gap analysis](./WATTBOT_GAP_ANALYSIS.md) remain the source of detailed findings.
Their evidence labels apply here: source-confirmed means statically inspected,
not executed locally. Published experiments are distinct from local results.

Pinned implementation references:

- **K:** KohakuRAG `f3d27c8d24616b75508795766355632640979e5b`:
  [hierarchical indexer](https://github.com/Kohaku-Lab/KohakuRAG/blob/f3d27c8d24616b75508795766355632640979e5b/src/kohakurag/indexer.py#L76),
  [retrieval and aggregation](https://github.com/Kohaku-Lab/KohakuRAG/blob/f3d27c8d24616b75508795766355632640979e5b/src/kohakurag/pipeline.py#L414),
  [image input](https://github.com/Kohaku-Lab/KohakuRAG/blob/f3d27c8d24616b75508795766355632640979e5b/src/kohakurag/pipeline.py#L675).
- **P:** PaperQA `c692d0dfeac4a0296599f7fe21a253a58b7ac12a`:
  [evidence discovery](https://github.com/Future-House/paper-qa/blob/c692d0dfeac4a0296599f7fe21a253a58b7ac12a/src/paperqa/docs.py#L456),
  [model-based extraction](https://github.com/Future-House/paper-qa/blob/c692d0dfeac4a0296599f7fe21a253a58b7ac12a/src/paperqa/core.py#L178),
  [Docling media reader](https://github.com/Future-House/paper-qa/blob/c692d0dfeac4a0296599f7fe21a253a58b7ac12a/packages/paper-qa-docling/src/paperqa_docling/reader.py#L38).
- **O:** OpenScholar `0e9b8fb912273d3dae39e593da86e4f6d3bf8de1`:
  [learned passage ranking](https://github.com/AkariAsai/OpenScholar/blob/0e9b8fb912273d3dae39e593da86e4f6d3bf8de1/src/open_scholar.py#L40),
  [feedback loop](https://github.com/AkariAsai/OpenScholar/blob/0e9b8fb912273d3dae39e593da86e4f6d3bf8de1/src/open_scholar.py#L639).
- **B:** BensonAnalyst `78d552437c33b8ee351b2e1e5cc06a67e02849d4`:
  [weighted RRF](https://github.com/BensonAnalyst/wattbot-2026/blob/78d552437c33b8ee351b2e1e5cc06a67e02849d4/src/wattbot/retrieve.py#L46),
  [answer formatting](https://github.com/BensonAnalyst/wattbot-2026/blob/78d552437c33b8ee351b2e1e5cc06a67e02849d4/src/wattbot/answer.py#L113).
- **A:** APEX `df3fea49e365520124453de85b70063a634c4b4d`:
  [sparse-to-dense cascade and cross-encoder](https://github.com/USTCAGI/CRAG-in-KDD-Cup2024/blob/df3fea49e365520124453de85b70063a634c4b4d/models/retrieve/retriever.py#L16).
  No detected root license in the previous inspected tree; direct reuse remains blocked.
- **ElectricSheep:** no accessible source/SHA/license; its numerical-tool and table
  claims remain publication-level hypotheses. No imported component is proposed.

WattBot HEAD at audit was `fc986c19a2c3853b58e331f41a86af065518977c`.
The [local source map](./LOCAL_SOURCE_MAP.json) is more precise for the untracked
experiment modules; all mapped hashes still match during this continuation.
The executed Phase C used lexical retrieval, not the available neural path.
Its [official result](../phase_b/phase_c_live_v1/official_result.json), 0.845454545
on 11 heavily investigated development questions, is a regression diagnostic.
There is no independent architecture comparison yet.

## Three viable choices

### A. Enhance the existing Phase C path

Keep its BM25 context assembly, strict live-response handling, known-ID cleanup,
bounded transport and the existing parser. Add the Phase D scale repair and
small query/neighbor improvements in a separate candidate runner.

This has the smallest migration and resource cost. The source contracts already
retain document/page anchors, and saved failures can become regression tests.
However, Phase D is an isolated saved-response replay experiment, not evidence
that the live generator improves. Fixed lexical shortlists and regex scope rules
do not establish multi-paper operand coverage. This is the fallback candidate
and initial control, not the preferred end state.

### B. Reproduce a complete upstream architecture

The most relevant full reproduction is K's document/section/paragraph/sentence
tree plus its WattBot planner and optional image route. Our existing sections and
pages make adaptation feasible. It requires a new node store, embedding/index
alignment, an immutable-ID adapter and separate model-weight/license decisions.
Its sparse results are appended; its reranking aggregates frequency/scores. It
does not supply learned cross-encoder ranking or source-grounded numeric proof.
Its embedded-raster parser also cannot guarantee recovery of vector charts.

A P reproduction provides a real subquestion/tool-agent loop and media-bearing
evidence, but imports Tantivy, lmi/aviary and model-based summarization, plus new
document/cache contracts and a replacement WattBot formatter. P's public registry
does not establish the paper's citation-traversal capability. O is principally
scientific synthesis over external passages; replacing its datastore with our
closed corpus is substantive adaptation. B is lightweight but loses table layout
and allows fallback citations. A has a permission blocker and mismatched web/CRAG
policies. ElectricSheep cannot currently be reproduced from inspected source.

Full K or P reproduction is a useful future controlled comparator if funded. It
is not justified as the default migration before an independent WattBot result.
Published PaperQA/OpenScholar/CRAG gains use different tasks, versions and metrics.

### C. Hybrid integration of verified mechanisms — recommended

Keep WattBot's source anchors, current corpus, indexes, strict output boundary
and execution receipts. Connect the existing sparse/dense/RRF/cross-encoder
infrastructure; independently construct a bounded hierarchy from retained
sections. Adapt P's original-Text-to-Context evidence contract and explicit media
reader interface. Use O's reranking and feedback interfaces as references for
local missing-evidence recovery, not its disabled peS2o feedback call. Add new
typed scope/quantity/proof contracts, which none of the audited systems supplies
end to end for WattBot.

This choice minimizes loss of existing evidence while addressing the observed
failure classes. It makes each upstream contribution independently removable and
testable. More components alone are not a reason to retain it: promotion requires
the [evaluation protocol](./EVALUATION_PROTOCOL.md), with Phase C as control.

## Proposed evidence flow and contracts

Question and supplied unit → plan required facts → sparse/dense candidates →
learned passage ranking and bounded structural expansion → original-span/media
evidence packets → scope and sufficiency checks → direct extraction or checked
calculation → grounded answer/citations → strict submission serialization.
An incomplete packet can trigger one bounded local recovery pass, then abstention.
Infrastructure failures remain failures and cannot masquerade as scientific NA.

The following objects are **new design requirements**, not claims about current
modules or upstream code:

- `QueryPlan`: answer shape, requested unit, named entities, required fact slots,
  comparisons, expected population/time/geography/scenario, and allowed operation.
  Derive from question/unit only; never from gold refs, evidence-type flags or IDs.
- `EvidencePacket`: stable paper ID, source PDF hash, extraction version, page,
  section/chunk/window IDs, exact original spans or image coordinates, modality,
  table/header/footnote links, retrieval trace and derived-summary provenance.
- `Quantity`: verbatim source value/unit/scale, Decimal value, dimension, numerator/
  denominator, period, population, geography, scenario, uncertainty and packet IDs.
- `EvidenceCheck`: each required slot mapped to support, qualifiers marked
  matched/conflicting/unknown, unresolved contradictions and recovery actions.
  Syntax and arithmetic can be deterministic; semantic scope remains fallible
  model/human assessment and must not be presented as a mathematical proof.
- `AnswerProof`: selected facts, expression tree or direct source selection,
  conversion factors with provenance, contributing packets, final units, claim-to-
  paper mapping and explicit answer/abstain/error state.

## PDF parsing, tables, figures and hierarchy

Retain [parsing](../../wattbot/parsing.py) and [atomic table chunking](../../wattbot/chunking.py)
as the baseline representation. Corpus counts in the gap analysis describe
labels, not extraction accuracy. Preserve the PDFs and create a versioned sidecar
for damaged or absent evidence, without rewriting the existing parsed corpus.

For tables, recover cell text, row and column header paths, merged-cell spans,
caption, units, footnotes and page-continuation edges. Each extracted scalar must
point to its cell plus defining headers/footnotes. A nearby caption is a candidate
link, not proof of table identity. Use explicit table labels and layout checks;
mark ambiguous joins unresolved. Keep alternate parses until source inspection
resolves them. Parent expansion cannot repair incorrectly extracted rows.

For figures/equations, render the source page when needed, including vector
content; store a crop and page-level fallback so clipped axes/legends are visible.
Use captions/section mentions/page text as retrieval anchors, then inspect pixels
with an approved vision model if necessary. Store visual readings as derived
measurements, including axis type, scale and precision. Do not invent exact digits
from an ambiguous plot. Initial page rendering needs no visual embedding index.

P's explicit Docling media route is the preferred parser-adapter experiment,
not a blanket corpus reparse. K proves optional image-byte retrieval/generation
is executable but does not guarantee vector-chart recovery. Current parsing
uses PyMuPDF4LLM; retention does not settle that dependency's separate license.
Review current PyMuPDF/PyMuPDF4LLM distribution terms as well as any new plugin.

Build document → section → existing chunk/window links using existing parent
section IDs and versioned content anchors. Expand just the defining paragraph,
table headers/footnotes or adjacent explanation needed for a slot. Do not average
all parent embeddings or build K's full store initially. Existing leaf vectors
remain valid only for unchanged text/tokenization; new text belongs in a separate
versioned index, later and only if approved.

## Hybrid retrieval, planning and multi-paper coverage

Use [NeuralRetriever](../../wattbot/neural_retrieval.py) modes D/E as candidate
implementations: BM25+BGE RRF, then optional existing MiniLM cross-encoder.
The [dense manifest](../../indexes/phase2/bge/manifest.json) records 14,184 windows,
384 dimensions and pinned BGE-small revision. There is no need to download Jina
or OpenScholar's peS2o datastore to test this hypothesis.

Keep the original question plus a small number of slot-specific queries. For a
ratio or cross-paper comparison, reserve evidence for both operands before a
global top-k cutoff. Named authors supply a soft prior; they cannot eliminate
other required papers. Merge candidate ranks with stable-ID deduplication, not
raw sparse/dense score addition. Cross-encoder relevance is a ranking signal,
not evidence sufficiency or probability of correctness.

Adapt document-ranked results to individual passages explicitly. Preserve both
the exact selected window and its surrounding original evidence. Current
[reranking](../../wattbot/reranking.py) truncates queries at 96 tokens; any future
adapter must log this and retain scope clauses through slot queries or an explicit
rejection. An unmarked token-split table row is not a valid intact row.

Proposed initial development budget: original plus at most three subqueries,
existing depth 200 per retrieval branch, at most 40 candidate documents, three
passages per document before ranking, and at most 12 primary evidence packets.
These are starting engineering limits, not tuned optima. All rendered prompt
tokens and media must fit a declared model-specific cap. Retain required headers
and operands; if they do not fit, reduce optional material or abstain rather than
silently truncate. Permit at most one recovery round and two targeted recovery
queries. Record every uncovered slot and additional packet.

## Sufficiency, scope and numerical reasoning

Use P-style model extraction to propose facts, retaining original spans/media.
Never let an LLM summary become the sole authority for a number or qualifier.
P's published evaluation reports that weaker relevance/context summarizers can
reduce accuracy; cheap extraction is an ablation, not a presumed safe shortcut.

A slot passes only with actual supporting evidence, not merely a matching paper.
For a comparison, verify both facts and the comparison relation. For a negative
claim or “most”, require distribution/denominator evidence rather than a single
example or industry aggregate. Explicitly distinguish measurement year from
publication year, projection from observation, all facilities from AI-specific
facilities, per-training from per-inference, and total from per-unit quantities.
Keep incompatible scopes as separate facts. Unknown qualifiers trigger recovery
or abstention; they cannot be filled with model background knowledge.

Allow direct answers when a packet supports the requested value/category. For
arithmetic, use an allowlisted expression tree over verified Quantity objects:
addition, subtraction, multiplication, division and explicitly defined aggregates.
Use Decimal; disallow arbitrary Python evaluation, network tools and fabricated
operands. Reject zero denominators, incompatible dimensions, unsupported annual
extrapolation, and invalid population joins. Unit conversions must preserve
source scale. Exact conventional factors such as kWh→MWh can come from a pinned
conversion registry; empirical factors such as carbon intensity must come from
cited evidence with location/year. Distinguish percent from percentage points,
energy from power, and CO2 from CO2-equivalent.

[Phase D source_quantities](../../experiments/phase_d/fixes.py) is a useful seed
for explicit magnitude provenance; it is not a general dimensional calculator.
ElectricSheep's inaccessible calculator and unlicensed WAG_BOT utilities are
not implementation dependencies. Preserve precision through computation; output
only source/question-justified rounding. Required pairs and accepted bracket
ranges retain distinct semantics; disagreement must not be hidden in a wide range.

## Generation, ensembles, citation grounding and abstention

Generate a structured candidate from the verified packet/proof bundle. Validate
shape, source IDs, quoted spans, arithmetic, units and required-slot coverage
before serialization. Retain raw output independently of parsing success. The
generic [response sanitizer](../../wattbot/generation.py) can strip unit words
and default malformed values to blank; it is not the acceptance boundary for the
proposed candidate. Keep it unchanged in the historical control.

An optional second model may challenge the evidence or check a specific disputed
scope/operand. Adopt it only if a prespecified development comparison justifies
its extra cost. K/B voting is executable, but agreeing numbers or unioned refs
can share an error. Reconcile proof objects, not three-significant-figure buckets.
No ensemble can fill a missing operand by majority vote.

Map every answer claim and operand to supporting paper IDs. Emit all independently
verified, directly relevant papers selected for that answer, and remove redundant
irrelevant evidence. “Minimal sufficient citations” means no unsupported padding;
it must not impose a one-paper ceiling when several relevant papers improve
official F1 against exhaustive gold sets. Evidence completeness and citation recall
are evaluated separately; gold references never guide inference. A valid ID or
post-hoc attribution model is not factual entailment.

Abstain when a required operand, scope match, visual precision or conflict
resolution remains unsupported after bounded recovery. Serialize value and all
present evidence fields as `is_blank`, retain the supplied unit and provide a
nonempty explanation. Keep error/retry exhaustion distinct from this scientific
decision in operational records. Calibrate policy on development under the
unchanged official scorer, not CRAG penalty rules or a universal confidence cutoff.

## Evaluation and resource decision

Follow the [evaluation protocol](./EVALUATION_PROTOCOL.md): use the 132 nonlocked
development questions for iteration, separating the 22 known exposed cases;
preserve the existing 64-question lock and all 49 frozen validation questions.
The 317 hidden-label test questions supply no tuning feedback. New LLM runs,
model downloads and index changes require a subsequent implementation decision.

Compare enhanced Phase C against the hybrid with paired, identical inputs and a
fixed generator. Measure all-slot evidence coverage, table/media fidelity, value
accuracy, citation F1, false answers on NA, false abstention, latency and resource
use. No predicted benchmark gain is assigned. Optional full K/P reproduction is
deferred until the smaller adapters establish a reason to fund it.

The existing dense artifact occupies about 105 MB including metadata; its recorded
CPU build took about 1,635 seconds and sampled roughly 0.94 GB peak process RSS.
Those are historical build receipts, not live inference estimates. Start with
cached CPU assets and one concurrent local model; measure memory/latency before
setting throughput expectations. Vision and stronger reranking may use an approved
GPU/API later, with separate model licenses and cost caps. The
[roadmap](./IMPLEMENTATION_ROADMAP.md) defines the first offline milestone and
fallbacks. No architecture work has been implemented by this research continuation.
