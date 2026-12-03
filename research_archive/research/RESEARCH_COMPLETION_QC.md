# Interrupted research continuation — completion and quality control

13 November 2026. **Research deliverables complete; implementation has not begun.**
Read this addendum alongside all six reports. Existing findings, manifests and
snapshots were preserved byte-for-byte; no previous report was rewritten.

## Recovery result and report status

At handoff, three of the six requested reports were present and substantial:

- [UPSTREAM_CODE_AUDIT.md](./UPSTREAM_CODE_AUDIT.md): completed static audits of
  six systems, with explicit inaccessible-source and licensing boundaries,
  published-result distinctions, execution paths and reuse judgments.
- [RAG_CAPABILITY_MATRIX.md](./RAG_CAPABILITY_MATRIX.md): completed side-by-side
  capabilities plus source/function, I/O, dependencies, tests and transfer risks.
- [WATTBOT_GAP_ANALYSIS.md](./WATTBOT_GAP_ANALYSIS.md): completed analysis of actual
  Phase C versus other available local modules, provenance/media/numeric gaps,
  historical pilots and the need for independent evaluation.

None of these three was an incomplete placeholder. The three requested design
reports were **missing**, rather than partly written, at recovery. This continuation
created them without replacing earlier work:

- [ACCURACY_FIRST_ARCHITECTURE.md](./ACCURACY_FIRST_ARCHITECTURE.md): complete
  comparison of enhanced Phase C, full upstream reproduction and hybrid integration;
  recommends the hybrid, with explicit evidence/quantity/scope/proof contracts,
  table/visual recovery, bounded planning, citation grounding and abstention.
- [IMPLEMENTATION_ROADMAP.md](./IMPLEMENTATION_ROADMAP.md): complete ranked five
  priorities, exact reuse/reference ledger, pinned commits/licenses, milestones,
  data/index adapters, acceptance tests, resources, evaluation gates and fallbacks.
- [EVALUATION_PROTOCOL.md](./EVALUATION_PROTOCOL.md): complete official-scorer
  protocol, 132-question tuning/64-question locked-development separation,
  contamination limits, label boundaries, paired analysis and release gates.

Supporting prior work also existed: [SOURCE_MANIFEST.json](./SOURCE_MANIFEST.json),
[LOCAL_SOURCE_MAP.json](./LOCAL_SOURCE_MAP.json),
[LOCKED_DEV_EVAL_MANIFEST.json](./LOCKED_DEV_EVAL_MANIFEST.json),
[LOCKED_DEV_EVAL_INPUTS.json](./LOCKED_DEV_EVAL_INPUTS.json) and selected
[source snapshots](./source_snapshots/). All are retained.

## Five important findings preserved and checked

1. **KohakuRAG has executable hierarchy and multimodal routes.** At
   `f3d27c8d24616b75508795766355632640979e5b`, its
   [indexer](https://github.com/Kohaku-Lab/KohakuRAG/blob/f3d27c8d24616b75508795766355632640979e5b/src/kohakurag/indexer.py#L76)
   builds the hierarchy; the
   [pipeline](https://github.com/Kohaku-Lab/KohakuRAG/blob/f3d27c8d24616b75508795766355632640979e5b/src/kohakurag/pipeline.py#L414)
   aggregates node occurrences/scores. The optional image path can send stored
   image bytes. This continuation reread those local code paths and verified the
   clone's HEAD. Its aggregation is not a learned cross-encoder. Neither raster
   extraction nor a caption guarantees complete table/vector-figure recovery.
2. **OpenScholar's peS2o feedback retrieval is inactive in the inspected path.**
   At `0e9b8fb912273d3dae39e593da86e4f6d3bf8de1`, retained
   [open_scholar.py](./source_snapshots/openscholar/src/open_scholar.py) line 658
   comments out the retrieval call; the adjacent optional `ss_retriever` branch
   may retrieve Semantic Scholar abstracts. This continuation reread the retained
   lines. The roadmap requires a new operational local recovery callback, not a
   claim that the default feedback loop already searches WattBot.
3. **PaperQA evidence selection/extraction is model-based.** At
   `c692d0dfeac4a0296599f7fe21a253a58b7ac12a`, retained
   [docs.py](./source_snapshots/paperqa/src/paperqa/docs.py) and
   [core.py](./source_snapshots/paperqa/src/paperqa/core.py) call the evidence
   summarizer and retain positive-scored contexts. These paths were reread. The
   [published evaluation](https://arxiv.org/html/2409.13740v2), already cited in
   the original audit, reports that weaker relevance/context summarizers can
   reduce accuracy. That remains an author-reported result, not a locally repeated
   experiment or a result for every plugin in the current commit.
4. **APEX reuse permission remains unestablished.** The original audit of
   `df3fea49e365520124453de85b70063a634c4b4d` reports no LICENSE/COPYING/NOTICE
   in its inspected tree and supplies
   [pinned retriever source](https://github.com/USTCAGI/CRAG-in-KDD-Cup2024/blob/df3fea49e365520124453de85b70063a634c4b4d/models/retrieve/retriever.py#L16).
   This continuation preserved that finding; it did not fetch a new tree or claim
   an independently renewed license search. Public code is not treated as a reuse
   grant. Only independently implemented mechanism hypotheses are proposed.
5. **ElectricSheep source claims remain UNVERIFIED.** Its GitLab source had no
   accessible checkout, SHA or license in the original audit. None was recovered
   here. The paper's tables/calculator/reasoning remain documented concepts and
   reported experiments; the roadmap has no ElectricSheep code dependency.

The other verified lightweight reference is BensonAnalyst
`78d552437c33b8ee351b2e1e5cc06a67e02849d4`, with MIT utilities/RRF and explicit
limits on fallback citations, float normalization and voting. Its existing clone
HEAD was rechecked. WAG_BOT `3410f93bf82c3cf618b5c89c462eca0faa4aad0c` also exists
locally, but is supplementary and unlicensed in the prior provenance findings;
it is not substituted for any of the six original upstreams. All three local
reference clones were clean on the continuation's Git status checks. Per-command
Git safe-directory settings were used; no global Git settings were changed.

## Cross-report consistency decisions

- All six reports distinguish source-confirmed execution from published results
  and local reproduction. No upstream inference/tests or new WattBot answer run
  occurred. There is no measured gain for the proposed hybrid.
- Phase C's [recorded official score](../phase_b/phase_c_live_v1/official_result.json)
  is 0.845454545 on 11 heavily investigated development questions. Phase D's
  0.913636364 is saved-response replay. Neither is used as generalization evidence.
- The gap report correctly notes that Phase C is lexical while neural modules
  exist. The design connects those modules through a passage adapter; it does not
  claim they were already used in Phase C or require rebuilding a new full index.
- Hierarchy expansion and parser repair are separate. A missing original figure
  can be revisited in the PDF, but cannot be reconstructed by attaching neighboring
  text. P/K media paths do not establish native dense image retrieval in P or
  complete vector-figure recovery in K.
- Scientific scope, arithmetic and all-operand coverage are new contracts to test,
  not capabilities acquired merely by importing an upstream agent. Semantic scope
  remains fallible; deterministic quote/unit/arithmetic validation has a narrower
  claim. New contracts are visibly marked proposed in the design reports.
- The earlier phrase “minimal sufficient citations” is interpreted as removing
  unsupported padding, not restricting every answer to one source. Official gold
  sets are exhaustive; multiple independently verified supporting papers may
  improve recall/F1. No gold reference set enters inference.
- The requested 75/20/5 metric is unchanged. The new evaluation protocol explains
  source-level diagnostic discrepancies: `row_bits` and per-type scores retain
  Jaccard, the headline uses F1, and optional evidence fields are omitted by the
  current metric join. Strict optional-field cleanliness is an additional contract,
  not an unofficial change to the headline score.
- The lock's input hash is a semantic digest, not a byte hash. Both identities
  match their respective definitions. Its quotas include NA metadata and all three
  eligible NA cases, so the 64 are a limited, quota-enriched development comparison,
  not a certified pristine random holdout. The tuning pool is 132, including 22
  known exposed cases and 110 others. The 49 frozen questions remain uninspected.
- Apache root declarations do not cover every plugin/weight. Kohaku's missing
  notice, Jina restrictions, P's AGPL plugin and current PyMuPDF terms remain
  dependency decisions. APEX, ElectricSheep and WAG_BOT direct reuse is not assumed.

## Preservation, snapshots and duplicate source inventory

[CONTINUATION_PRESERVATION.json](./CONTINUATION_PRESERVATION.json) records the
start-of-continuation SHA-256 for 93 pre-existing research/source/config files.
Final [machine-readable checks](./CONTINUATION_QC_RESULTS.json) verify all 93
unchanged, all 15 local source-map entries unchanged, scorer hash unchanged,
64 unique locked IDs in manifest order and zero exclusion overlap. Relative
Markdown file links in the six reports and this QC addendum are checked for
existence. External pinned URLs are citations; their availability/authenticity
was not newly validated over the network.

The [source provenance inventory](./SOURCE_PROVENANCE_INVENTORY.json) hashes all
32 retained snapshot files, totaling 846,899 bytes, with canonical repo, pinned
commit, upstream path and attribution status. They are selected P/O audit excerpts,
not complete installations; root licenses are retained. Their origin at a commit
is attributed to the prior audit, not independently re-fetched by this continuation.
No additional upstream source was copied into research.

An exact-byte duplicate scan covered 205 selected source/documentation/license
files in WattBot modules/experiments, the three external checkouts and snapshots.
It excluded datasets, model weights, binary indexes, caches and Git internals.
The sole exact duplicate group is the deliberately retained Benson MIT notice:
[local LICENSE-Benson.txt](../../experiments/phase_b/LICENSE-Benson.txt) and
[upstream LICENSE](E:/ref_repos/wattbot-2026/LICENSE), SHA-256
`05cf945d6809ae5a8a26187cbee7e0a3cb3f1e979eafb86800d85651dff26d73`.
There are no exact-byte snapshot duplicates within this selected scan. This does
not assert the absence of duplication in all disks or of adapted fragments:

- [benson.py](../../experiments/phase_b/benson.py) contains a licensed adapted
  subset of upstream answer/number utilities, documented in
  [PROVENANCE.md](../../experiments/phase_b/PROVENANCE.md). It is conceptual/partial
  source duplication, not an identical whole file; preserve its attribution.
- Every snapshot intentionally duplicates an upstream source path at its recorded
  SHA. No matching P/O full checkout was found among the three existing local
  reference repositories. Do not clone another repo merely to replace these files.

Recommended future structure: one external repo cache per canonical URL and
immutable SHA; a manifest with upstream paths, content hashes, licenses/notices and
inspection status; minimal licensed excerpts when needed offline; separately
attributed local adapters and separately versioned model/index artifacts. Retain
all existing snapshots now. No deletion, relocation or automatic deduplication ran.
Research outputs are ignored by the existing Git ignore rules; their presence
and hashes, not `git status` alone, establish completion. No ignore rule was changed.

## Remaining uncertainties and review boundary

The five source distinctions above are preserved, but there is still no measured
independent WattBot comparison, general claim-level evidence benchmark, validated
media reconstruction accuracy or calibrated rare-NA policy. Actual inference
memory/latency/cost for the proposed pipeline is unknown. Historical build receipts
are explicitly labeled and no speed/accuracy extrapolation is promised.

Source snapshots do not include every upstream dependency/license artifact; any
port requires the exact applicable license/notice and dependency/model review.
ElectricSheep remains inaccessible; APEX/WAG_BOT lack established reuse grants;
Kohaku's notice packaging is unresolved. The instruction-referenced
`RTK.md` is missing from this workspace and its checked parent path,
so its contents could not be applied. This is disclosed rather than fabricated;
it did not require restarting or discarding the existing research.

The next review decision is whether to authorize **milestone 1: the offline
retrieval-to-evidence adapter**, after milestone 0's manifest/label-boundary setup.
It uses cached assets and existing indexes, exact spans and synthetic/exposed
regressions; it needs no paid calls, new weights or full index rebuild. This
continuation stops at research: no inference implementation, paid LLM requests,
model downloads, index rebuilding, frozen-validation inspection, scorer edits,
commits or pushes occurred.
