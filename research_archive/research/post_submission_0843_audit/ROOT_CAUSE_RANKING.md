# Root-cause ranking and research decision

## Strongest evidence-supported bottlenecks

1. **Answer-bearing passage coverage, despite an intact native corpus.** q243's
   correct document is retrieved into contexts but its stored 6.1-billion passage
   is omitted; q222's correct table document is absent from final contexts even
   though authentic table operands are indexed. Native recovery mainly repeats
   dense/frequency retrieval and its general page scan is restricted to exact-rate
   failures. No initial-candidate logs exist to blame embeddings alone. This is the
   strongest minimal engineering experiment; no full index rebuild is justified.
2. **Semantic entity/scenario and table-operand alignment, not arithmetic alone.**
   q133's source-valid A100 quote is the wrong operating scenario; q222 combines
   other reporting sources/denominators and invalid table coordinates. Current
   exact-rate guard fixes the documented q133 pattern; extrapolating to all
   entity/year/table cases is unproven. Broad duplicate mandatory schemas already
   regressed badly, so prefer minimal source-page/header context rather than revive
   that implementation without new evidence.
3. **Citation/support preservation after evidence selection.** q135 produces the
   correct Boolean with a different reference set; original native 18 has F1
   .637037 and incomplete multi-paper reference coverage. That native baseline is
   not the final source-bound production architecture. Do not call scientifically
   valid alternate evidence wrong solely because it is outside gold refs; prioritize
   complete actually used source chains and precision, not indiscriminate citations.

Historically strong Boolean/categorical serialization losses are **already
addressed**, not a reason to add another serializer or claim new improvement.
Figure/equation recovery is materially different and worth targeted probes only
after a development case proves its necessity; the three original confirmation
Figure cases were correct. Decimal arithmetic exists and is not the first missing
component.

## What this audit cannot establish

- Which individual test answers are wrong, hidden value accuracy/citation F1/NA
  components, or how much each mechanism contributed to .843.
- Initial retrieval versus aggregation selection loss, absent candidate logs.
- Current exact production accuracy on fresh authorized labels: the historical
  24 cases use multiple source/prompt/serializer revisions and are now exposed.
- Guaranteed gain from any new method, general visual deficiency, or universal
  benefit from a learned reranker or multi-agent loop.
- Independent generalization of the later 8/8 scoped replay; it is an exposed
  mechanism validation, not the .960 objective achieved.

## Ranked interventions

1. **First, bounded question-directed native page recovery for incomplete evidence**
   in already retrieved documents. Reuse original child hierarchy and source packets;
   fixed candidate/page/prompt bounds; no new paid planner, model, weights or index.
   Its scope is passage recovery, not a new semantic verifier and serializer bundle.
2. **Second, page/header-aware candidate selection/operand alignment**, comparing
   the current source-bound head against a minimal FinQA-style header-linked
   navigation or local OpenScholar cross-encoder reranking pattern. Keep Decimal
   and citations; trained TAGOP/FinQA financial models are not already integrated.
3. **Third, citation-complete source-chain selection** for genuine cross-paper
   comparisons, using original supporting facts and scope boundaries. Evaluate
   precision/recall separately; do not reconstruct test citation sets from gold.

ColBERT short-list reranking is the strongest verified materially different
retrieval-model comparator, but requires separately licensed pinned weights and
resource validation. ColPali/DePlot/UniMERNet address different visual failure
classes, not substitutes for the text/table coverage diagnosed here. Trident's
page annotation is an interesting protocol pattern; code/license not verified.

Proceed to ROUND 2 only after user approval; design and acceptance plan are in
RECOMMENDED_TECHNICAL_DESIGN.md and ROUND_2_PLAN.md. No intervention implemented
or inference executed during this audit.
