# Implementation roadmap — proposed, pending review

13 November 2026. Implements the recommended hybrid in the
[architecture decision](./ACCURACY_FIRST_ARCHITECTURE.md), subject to the
[evaluation protocol](./EVALUATION_PROTOCOL.md). This document is a sequence of
future changes, not authorization or evidence that those changes have run.
No inference code, scorer, existing index or historical result was modified.

## Ranked five highest-value improvements

Ranking reflects score exposure, observed failure classes and available source
contracts, not an estimated benchmark gain. Evidence retrieval and proof contracts
are built together; the numerical component is completed before expensive media
or ensemble expansion.

1. **Slot-aware hybrid retrieval and bounded hierarchy expansion.** Reuse the
   existing BGE/BM25/RRF/cross-encoder infrastructure and reserve evidence for every
   comparison operand. Addresses missing or wrong passages in the 75% value term
   and missing papers in the 20% citation term. First acceptance: selected windows
   retain exact anchors and every required slot is either supported or explicitly
   missing; a good top-ranked paper cannot crowd out the second required source.
2. **Source-grounded quantities, scope and checked computation.** Build on Phase
   D's exact-scale extraction, then add typed dimensions/period/population and an
   allowlisted Decimal expression evaluator. Addresses plausible but wrong values
   and magnitude errors. First acceptance: unsupported operands, mismatched scope
   and ambiguous source values cannot produce a computed answer.
3. **Targeted table, figure and equation recovery.** Keep baseline parsing, add
   versioned cell/header/footnote graphs and page/crop evidence only where needed.
   First acceptance: each scalar can be traced to original cells or pixels,
   including units, axes and continuation headers. Page-level rescue must cover
   vector figures that embedded-raster extraction misses.
4. **Evidence sufficiency, grounded citations and calibrated abstention.** Use
   proof-to-paper mapping, bounded missing-slot recovery and strict serialization.
   First acceptance: invented/irrelevant citations and scientific NA are handled
   explicitly; transport/schema errors never count as successful abstentions.
   Basic known-ID and status checks are prerequisites in milestone 1, not postponed.
5. **Adaptive extraction and optional independent model checking.** Adapt PaperQA
   subquestion extraction and OpenScholar feedback interfaces to the local corpus.
   Compare original spans versus model summaries; add a second verifier/model only
   after a paired development benefit survives its latency/cost and error review.
   Do not begin with a full agent framework or model-vote union.

## Exact source and reuse ledger

All upstream SHAs are immutable references from the preserved
[source manifest](./SOURCE_MANIFEST.json). WattBot HEAD at audit is
`fc986c19a2c3853b58e331f41a86af065518977c`; use
[LOCAL_SOURCE_MAP.json](./LOCAL_SOURCE_MAP.json) and a fresh candidate manifest for
actual working files. The continuation verified that all 15 mapped file hashes
still match. Historical artifact configurations and source maps remain immutable.

### Existing WattBot — keep and adapt through a new experiment namespace

- [parsing.py](../../wattbot/parsing.py): `parser_config`, `structure_document`,
  `parse_corpus`; retain source hashes, boxes, pages and parent sections.
  [chunking.py](../../wattbot/chunking.py): `chunk_document`, atomic table behavior.
- [retrieval.py](../../wattbot/retrieval.py): `Retriever.search`, BM25 control.
  [dense.py](../../wattbot/dense.py): `DenseRetriever`, integrity checks.
  [fusion.py](../../wattbot/fusion.py): `reciprocal_rank_fusion`, document grouping
  and candidate selection. [neural_retrieval.py](../../wattbot/neural_retrieval.py):
  `NeuralRetriever.search`, modes D/E. These are available code, not the executed
  Phase C answer path.
- [neural_context.py](../../wattbot/neural_context.py): `passage_windows`,
  `expand_same_section`; [reranking.py](../../wattbot/reranking.py):
  `PassageReranker.rerank`. Add an adapter for passage lists/selected windows;
  do not pass its document-level result as if it were the old chunk interface.
  Flag query truncation and overlong table-row fallback explicitly.
- [phase_b/live.py](../../experiments/phase_b/live.py): locking, durable reservation,
  raw reply persistence, strict checks and usage receipts;
  [transport.py](../../experiments/phase_b/transport.py): `bounded_call` and explicit
  request limits. Reuse operational behavior without editing baseline run files.
  Its hardcoded pilot workflow is not an independent evaluator; use a new runner.
- [phase_b/integration.py](../../experiments/phase_b/integration.py): table-expansion
  and known-ID behavior as control/regression references;
  [phase_d/fixes.py](../../experiments/phase_d/fixes.py): `span_text`,
  `source_quantities`, `decompose`, `assemble` as limited seeds. Phase D's lexical
  relevance heuristics and scalar converter need generalization and tests.
- [phase_b/benson.py](../../experiments/phase_b/benson.py): retain the existing
  licensed type/citation utilities, but isolate float/magnitude parsing from the
  new Decimal path. [generation.py](../../wattbot/generation.py) remains the
  historical formatter/sanitizer reference, not the new proof validator.
- [Score.py](../../Score.py): call `score` unchanged in a separate grading process;
  never import a different upstream scorer as its replacement.

### Upstream mechanisms eligible for an adapter or reference implementation

**BensonAnalyst/wattbot-2026**, `78d552437c33b8ee351b2e1e5cc06a67e02849d4`.
Reuse the existing local adaptation and its retained
[MIT notice](../../experiments/phase_b/LICENSE-Benson.txt).
[src/wattbot/retrieve.py](https://github.com/BensonAnalyst/wattbot-2026/blob/78d552437c33b8ee351b2e1e5cc06a67e02849d4/src/wattbot/retrieve.py#L46)
is a weighted-RRF reference; our local fusion is sufficient initially.
[answer.py](https://github.com/BensonAnalyst/wattbot-2026/blob/78d552437c33b8ee351b2e1e5cc06a67e02849d4/src/wattbot/answer.py#L113)
provides type/citation format utilities. Exclude citation substitution, float-based
scale acceptance, three-significant-figure voting and exception-to-blank behavior.
Local clone already exists at `E:/ref_repos/wattbot-2026`; do not install its
competing top-level package into WattBot.

**Future-House/paper-qa**, `c692d0dfeac4a0296599f7fe21a253a58b7ac12a`.
Selected files already exist under [the snapshot](./source_snapshots/paperqa/).
Exact ports to consider after review:

- [docs.py](./source_snapshots/paperqa/src/paperqa/docs.py),
  `Docs.retrieve_texts/aget_evidence`: retain original Text/Doc associations while
  creating scored evidence; adapt into WattBot packets, not its long-form schema.
- [core.py](./source_snapshots/paperqa/src/paperqa/core.py), `_map_fxn_summary`:
  model-based extraction and media attachment; retain numbers/spans independently.
- [agents/tools.py](./source_snapshots/paperqa/src/paperqa/agents/tools.py),
  `GatherEvidence/GenerateAnswer`: bounded local tool interfaces only.
- [types.py](./source_snapshots/paperqa/src/paperqa/types.py),
  `PQASession.populate_formatted_answers_and_bib_from_raw_answer`: known-context
  mapping reference; stripping an invalid key must invalidate its unsupported claim.
- [Docling reader](./source_snapshots/paperqa/packages/paper-qa-docling/src/paperqa_docling/reader.py):
  explicit table/picture/formula representation adapter, preserving WattBot IDs.

Root license is [Apache-2.0](./source_snapshots/paperqa/LICENSE); retain applicable
copyright, license and any upstream notices for copied portions. Full framework
installation brings lmi, aviary, Tantivy/LiteLLM and plugin dependencies. Avoid
those unless the selected adapter actually needs them. MMR internals in lmi were
not audited. The PyMuPDF plugin is separately AGPL-3.0 according to the prior
audit; its license file is not among the retained snapshots, so obtain and review
the pinned notice before any port. Pin Docling explicitly; installed-package
reader preference must not choose a different backend silently. Parser/model
assets need a separate dependency lock and license review.

**AkariAsai/OpenScholar**, `0e9b8fb912273d3dae39e593da86e4f6d3bf8de1`.
Use the existing [snapshot](./source_snapshots/openscholar/) and
[Apache-2.0 license](./source_snapshots/openscholar/LICENSE).
[src/open_scholar.py](./source_snapshots/openscholar/src/open_scholar.py),
`rerank_paragraphs_bge/reranking_passages_cross_encoder` and
`get_feedback/process_feedback` are interface references. Prefer the already
cached local reranker initially; a FlagEmbedding/BGE reranker is a later separately
pinned model experiment. Do not copy optional citation-popularity scoring,
length-ratio edit acceptance or positional IDs. The peS2o feedback call at line
658 is commented; implement an actual local recovery callback independently.
Full upstream execution imports torch/vLLM and a large external retrieval stack;
none is required for a small interface adapter. Model/data licenses are separate.

**Kohaku-Lab/KohakuRAG**, `f3d27c8d24616b75508795766355632640979e5b`.
Reuse the existing checkout at `E:/ref_repos/KohakuRAG` read-only as a reference.
Exact references: [indexer.py](https://github.com/Kohaku-Lab/KohakuRAG/blob/f3d27c8d24616b75508795766355632640979e5b/src/kohakurag/indexer.py#L76),
`DocumentIndexer._build_tree/_embed_tree/_propagate_embeddings`;
[datastore.py](https://github.com/Kohaku-Lab/KohakuRAG/blob/f3d27c8d24616b75508795766355632640979e5b/src/kohakurag/datastore.py#L702),
`KVaultNodeStore.get_context`;
[pipeline.py](https://github.com/Kohaku-Lab/KohakuRAG/blob/f3d27c8d24616b75508795766355632640979e5b/src/kohakurag/pipeline.py#L675),
`retrieve_with_images/structured_answer`;
[captioning script](https://github.com/Kohaku-Lab/KohakuRAG/blob/f3d27c8d24616b75508795766355632640979e5b/scripts/wattbot_add_image_captions.py#L329).
Independently implement bounded parent links/page rescue first. Direct ports are
gated on resolving missing root license/notice packaging despite declared Apache.
Full reproduction needs VectorKVault, embeddings/image store and optional kogine
workflow/caption dependencies. Jina-v3/v4 model licenses are separate and restricted;
do not substitute those weights based on the package's declaration. No K code or
Jina weights are required for milestone 1.

**APEX**, `df3fea49e365520124453de85b70063a634c4b4d`, and **ElectricSheep**, SHA
unavailable, are architecture references only. The prior audit inspected APEX
through the connector; no local snapshot establishes new permission. Do not port
APEX or depend on inaccessible ElectricSheep code. `E:/ref_repos/WAG_BOT` at
`3410f93bf82c3cf618b5c89c462eca0faa4aad0c` is an additional pre-existing reference,
not one of the six audited systems; its code was not copied and its missing license
remains a blocker. Use standard-library Decimal and an independent evaluator.

## Milestone 0 — freeze candidate inputs and evaluation boundary

After research review, create an isolated experiment namespace, proposed
`experiments/accuracy_first/`, with `manifest.json`, `runner.py` and `evaluation.py`.
These are new proposed paths, not existing implementations. Keep all existing
modules, responses and manifests unchanged. Record source/config hashes, selected
local asset revisions, index IDs and inference-field allowlist. Reuse the
[preserved 64-question lock](./LOCKED_DEV_EVAL_MANIFEST.json); do not regenerate it.

Acceptance: inference accepts only ID for joining/logging, question and supplied
unit; altering an ID cannot change an answer. Gold answer, ref IDs, evidence flags,
quotes, Usage and old scored records cannot enter inference or cache keys.
Separate the baseline/candidate runner from the grader. Hash mismatch, duplicate
ID, schema error and label-bearing input fail closed. Mocks test resume, request
reservations and errors without API calls. Do not invoke the older broken Phase-3
CLI to establish the new baseline.

Resources: CPU and small JSON manifests, no model loading or paid requests.
Checkpoint: zero frozen-validation access; all original preservation hashes match.

## Milestone 1 — offline retrieval-to-evidence contract

**First implementation milestone.** Proposed new modules: `contracts.py`,
`retrieval_adapter.py`, `hierarchy.py`; tests for anchors, passage selection,
coverage and scope-preserving context. Reuse the exact local modules listed above.
Map existing document results and their `passages` into EvidencePackets, preserving
`selected_text`, chunk/window IDs, source PDF hash, pages and boxes. Build a sidecar
parent/neighbor graph from existing sections, with no text re-extraction or index
rewrite. A table window's repeated headers may be noncontiguous with its row:
represent constituent source spans rather than claiming one contiguous quote.

Use synthetic/mocked rankings and already exposed development regressions first.
Subsequent local retrieval measurements may use only the 132-question tuning pool,
not the 64 locked inputs. Compare BM25 control, hybrid D, hybrid E and expansion
individually with cached assets only. Stop if assets are missing or incompatible;
do not auto-download or rebuild. Independent evidence annotation on tuning cases
must distinguish paper recall from all-slot passage coverage.

Acceptance tests:

- Both required papers/operands survive distractors and document caps; a same-author
  prior cannot suppress another named source.
- Selected window and rendered prompt contain the same evidence; quote offsets
  round-trip to source. Repeated headers have separate anchors. Missing links,
  cross-document neighbor joins and stale chunk/index hashes are rejected.
- Long queries retain scope in subqueries or flag unresolved truncation. An
  overlong table row is marked incomplete rather than accepted as an intact row.
- Every slot is supported or reported missing. No citations are fabricated to
  repair an empty result. Context tokens are capped without cutting required facts.

Resources: existing roughly 105 MB BGE index, cached 384-dimensional embedder and
approximately 92 MB reranker download receipt; these are artifact sizes, not RAM.
Exact cached model pins are BAAI/bge-small-en-v1.5
`5c38ec7c405ec4b44b94cc5a9bb96e735b38267a` from the
[embedding asset manifest](../../data/phase2/models/embedding.json), and
cross-encoder/ms-marco-MiniLM-L6-v2
`233902d25c440f23af6f7d6e94d2946bac0bee0a` from the
[reranker asset manifest](../../data/phase2/models/reranker.json).
Reuse the recorded existing environment versions as the initial compatibility
baseline: sentence-transformers 5.1.2, transformers 4.57.6, torch 2.9.1+cpu,
faiss-cpu 1.13.2, bm25s 0.3.16 and tokenizers 0.22.2, as recorded in the
[dense manifest](../../indexes/phase2/bge/manifest.json). These are historical
receipts, not a fresh environment certification; verify installed compatibility
before execution. New optional parser/agent dependencies need their own lock.
CPU with one active model is the initial target. Historical host has about 16 GB
RAM, but had only about 2.2 GB available at one recorded build; measure current
free memory and peak RSS before setting parallelism. No GPU requirement for
contract tests. Targeted retrieval latency is measured, not promised.

Checkpoint: deterministic offline evidence and operational tests pass; document,
passage and all-slot coverage plus p50/p95 latency are reported on tuning data.
Do not claim answer-score gains from this milestone. Fallback: existing BM25
retrieval adapter and explicit missing-slot status if dense/reranker load fails.

## Milestone 2 — typed quantities, scope and safe computation

Proposed new `quantities.py`, `scope.py`, `calculator.py`, `proof.py` and associated
fixtures. Reuse Phase D's scalar source-validation ideas without transferring its
question-specific heuristics as a general verifier. Store exact numeric tokens,
magnitude, units and defining qualifiers with the source anchor. Accept only an
allowlisted operation tree whose leaves are verified quantities.

Data adaptation: source row/column references attach when present; plain prose
remains a valid direct fact. Unit registry distinguishes exact conventional factors
from empirical, cited factors. No re-embedding is needed for evidence sidecars.

Acceptance: million/base/target-scale conversions, scientific notation, negative
values, percent versus percentage points, power versus energy, denominator-zero,
annual versus per-event values, population/year mismatches, contradictory equal
mantissas, rounding near scorer tolerance, ordered task semantics for pairs versus
ranges, and an unsupported operation all have positive and rejection fixtures.
Arbitrary code execution and empirical-factor invention are impossible at the
calculator boundary. Semantic checks must expose unknown/conflict rather than
pretend regex matching establishes meaning.

Resources: standard-library Decimal and small fixture data. Extraction models are
mocked initially. Checkpoint: arithmetic/provenance fixtures and historical
regressions pass; future answer runs compare this addition with retrieval fixed.
Fallback: direct-source answers only; unresolved calculations abstain explicitly.

## Milestone 3 — targeted media and table sidecars

Proposed new `media.py`, `tables.py` and an explicitly configured Docling reader
adapter. No full framework install or corpus-wide reparse by default. Begin with
a small, manually checked tuning-only sample covering merged headers, continued
tables, footnotes, scanned pages, vector charts, logarithmic axes and formulas.
Use retained PDFs and save PDF/page/crop hashes plus coordinate transforms.

Dependencies: pin chosen renderer, Docling/OCR plugin versions and their model
assets after license review. Current PyMuPDF/PyMuPDF4LLM terms also require review;
the existing package is not automatically license-cleared. Third-party APIs need
separate later authorization. Do not introduce the AGPL PaperQA plugin by implicit
reader selection. Full model downloads are not part of this research or milestone
1; offline/manual fixtures can precede them.

Acceptance: scalar-to-cell/header/footnote provenance; explicit unresolved
continuations; full-page fallback for missing vector content; consistent page
numbering and bbox transforms; no generated caption treated as original evidence;
uncertain digit/axis readings fail safely. Compare selective parsing with baseline
on the same inspected pages. Record omissions, not just counts of media labels.

Resources: streaming one rendered page/crop at a time; estimate raster memory as
width × height × channels × simultaneous buffers and measure actual RSS. OCR and
vision costs depend on approved assets/provider. Cap page rescues per question
and image tokens before any live run. New searchable text requires a separate
sidecar index/version later, never patch vectors into an incompatible old index.
Fallback: original-page inspection or explicit insufficient-visual-evidence state.

## Milestone 4 — bounded evidence extraction, recovery and answer gate

Proposed new `planner.py`, `extractor.py`, `recovery.py`, `answer_gate.py` and
`submission.py`. Adapt selected Apache P/O interfaces from the ledger, with notices
for any copied code. A local missing-slot callback replaces O's inactive peS2o
call; no web/parametric evidence can enter the closed-corpus answer proof.

Use original question plus at most three subqueries, one recovery round/two local
queries, at most 12 primary packets and declared text/media/call caps. These are
initial development settings from the architecture, changeable only on tuning
data. Hard whole-question deadline covers every model call, including fallback.
P's timeout can otherwise issue an extra answer call; do not inherit that behavior.

Acceptance: weak-summary extraction cannot erase decisive original units; missing
operands cause targeted recovery; exhausted recovery becomes scientific abstention;
schema/transport failures remain errors. No output-length acceptance, fallback
citation, popularity-derived reference or citation union. Clean abstention blanks
all present evidence fields while keeping a nonempty explanation and supplied unit.

Resources: zero-cost mocks first. Future authorized live runs reserve tokens/cost
for extraction, generation, recovery and optional verification in advance. Use
provider receipts, not O's word-count prices. Do not assume the historical pilot
budget covers these new calls. Checkpoint: official development comparison under
the evaluation protocol, plus separate citation entailment/coverage diagnostics.
Fallback: single extractor/generator, no agent loop, original-span evidence retained.

## Milestone 5 — controlled comparison and optional model upgrades

Tune candidate configurations and ablations on the 132 nonlocked development
questions. Retain the 22 exposed cases as explicitly contaminated regressions.
Compare B0 historical Phase C behavior, B1 enhanced Phase C, and H hybrid. Add
summarizer-strength, stronger reranker, vision and second-model arms only if their
earlier development evidence warrants the additional budget. Full K/P reproduction
is optional future research, not a prerequisite to the first decision.

Before opening the 64 lock, choose one challenger versus B0, freeze artifacts,
budgets, prompts and analysis, and follow the single-comparison rule. No paid run
is authorized by this roadmap. A locked failure does not justify tuning then
claiming the same set is held out. Frozen 49-question validation remains untouched
until a separate final release decision; hidden-test leaderboard feedback is never
a development objective.

Promotion requires protocol integrity, passing acceptance tests, actual measured
official-score evidence and recorded resource tradeoffs. If results are inconclusive,
retain the control and report uncertainty rather than invent a gain. Keep independent
feature flags and versioned artifacts so each component can be disabled or rolled
back without deleting previous experiments.

## Provenance and storage cleanup proposal — no deletion

Retain all existing [snapshots](./source_snapshots/), clones and reports. The
[continuation QC](./RESEARCH_COMPLETION_QC.md) records content duplicates and their
scope; the [source inventory](./SOURCE_PROVENANCE_INVENTORY.json) supplies file
hashes. These are audit excerpts, not installable upstream packages. No complete
repository was copied into research by this continuation.

For future work, use one external checkout/cache per canonical repo and SHA;
record canonical URL, upstream path, commit, fetched-file hash, license/notice path,
inspection status and adapter owner in a versioned manifest. Keep small licensed
excerpts only where an offline audit needs them; point to the checkout for the rest.
Store local ports with attribution and tests in the experiment namespace, and keep
model/index manifests separately from source. Any future deduplication or relocation
is a reviewable cleanup task; do not delete, overwrite or silently symlink historical
snapshots as part of implementation.
