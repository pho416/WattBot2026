# Evidence recall: what is measured and what is not

DEVELOPMENT_EVIDENCE_RECALL.csv covers **267 saved prediction versions on 50
distinct permitted development IDs**. This is not 267 independent questions.
Version-level paths retain candidate/configuration identity. No protected answers
or hidden test oracle were used. Label access was separate from existing inference.

## Stage observability

`native_evidence` is the native selected, parent-expanded context, **not the full
initial vector candidates nor the pre-reranking list**. Those earlier lists are
not durably stored in the inspected question records. Thus initial candidate and
pre-reranking passage recall remain **not_logged**, not zero or one. Some historical
metrics named retrieved-gold recall used final evidence/citations and must not be
relabelled as initial retrieval recall.

The new CSV measures gold document overlap in native selected contexts and proof
packets. Exact quoted-gold-string coverage is a conservative whitespace-only
diagnostic where the gold materials contain an explicit quote. Literal gold-value
presence is only a proxy: `6100000000` may be expressed as `6.1 billion`, and a
number can occur in an unrelated scope. Neither proxy proves complete operands.
Selected operand correctness is not independently annotated for all versions.

## Three development-only source counterfactuals

ORACLE_SOURCE_COVERAGE.json uses SQLite **mode=ro** and the installed native
MessagePack decoder on stored text nodes. It verifies the native DB hash before
and after. No embeddings, search, reindexing, generation, or full-corpus reparse.
Gold document/operand hints were used exclusively as diagnostic oracles on these
previously exposed eligible development cases. They are never deployable outputs.

| Case | Preserved source/index evidence | Saved selected evidence and earliest established loss |
|---|---|---|
| q243 | `dodge2022:sec1:p1` and sentence `s6` explicitly state pretraining a **6.1 billion parameter language model**; six matching stored nodes across the document. | Dodge document reached selected contexts, but inspected contexts select pages 2/3 rather than the answer-bearing introduction/abstract passage. Scientific attempts declare scoped operand absent. Passage coverage is lost **no later than native context selection**; initial-search versus aggregation loss cannot be distinguished. |
| q222 | `gao2025:sec21:p44`, original PDF page 21, preserves Table 1 header, Gemma2 **1,247.61 tCO2e**, BLOOM **50.5** and footnote marker `a`; eight matching nodes. | Gold document absent from saved native selected contexts; attempted proof instead selects luccioni2025c quantities **30**, **131**, or **1247.61**, with invalid cell/header references. Earliest observable problem is missing correct document in final native selection, followed by wrong source/model scope and binding failures. Not evidence that arithmetic itself failed. |
| q133 | `griggs2024:sec10:p23`, page 10, states **1–2 req/s**, **H100** underutilization and exorbitant costs; four matching nodes. | Fresh historical proof chose page-7 **A100** generic low-rate prose despite gold doc overlap. Semantic scenario selection failed; number/string membership alone accepted the wrong entity. Exact-rate requirement and hierarchy recovery already exist in the final production source. The later 8/8 exposed replay is not independent confirmation. |

q222 arithmetic oracle: `Decimal('1247.61') / Decimal('50.5') =
24.705148514851485...`, within the labeled [24.21,25.2] interval. This establishes
that correct bound operands suffice for the simple division, not that WattBot
autonomously selects them. Footnotes and differing reporting boundaries still need
source review; a nearby plausible denominator is not interchangeable.

## Official development evidence-type results (overlapping types)

Full version-specific denominators, official subgroup scores, correctness and F1
are in DEVELOPMENT_METRICS.json. Selected examples:

| Historical cohort/candidate | n | Correctness | Official score | Citation F1 |
|---|---:|---:|---:|---:|
| Production development + saved serializer replay | 8 | 7/8 | .881250 | .875 |
| Disjoint serialized development, original saved generation | 8 | 5/8 | .668750 | .750 |
| Source-span fresh production, before final scoped correction | 8 | 7/8 | .906250 | 1.000 |
| Original frozen-18 Kohaku native | 18 | 10/18 | .594074 | .637037 |
| Original frozen-18 PaperQA native | 18 | 10/18 | .594074 | .637037 |

For the first replay: Quote n=7, score/correctness/F1=1; Table and Math each n=1,
score=.05, correctness=0, F1=0 (the same q222, not two errors). For the source-span
fresh eight: Quote n=7, correctness=6/7, score=.892857; Table n=1, all correct.
For frozen-18 native Kohaku: Table n=5, correctness=.4, score=.49; Math n=8,
correctness=.5, score=.545; CrossPaper n=5, correctness=.4, score=.462; Reconcile
n=2, correctness=.5, score=.505; Figure n=3, all correct. These small, different
historical cohorts do not establish a visual bottleneck or production-type rates.
is_NA has zero cases in these cohorts; other versions' counts are in the JSON.

The existing negative duplicate-evidence-schema experiment scored **3/8, .406250**
against a **7/8, .856250** saved-response/serializer comparator. Preserve its
rejection. Do not combine these different versions into an invented current score.

## Missing measurements before causal claims

Record query-wise candidate IDs/scores, aggregation order, expansion lineage,
pre/post selection packet IDs and retained source spans in a future single-change
experiment. That instrumentation can distinguish retrieval versus selection.
Current evidence already establishes that the diagnosed passages exist in the
preserved native index; it does **not** justify rebuilding all 122 PDFs.
