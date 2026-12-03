# Evidence-based taxonomy and dedicated risk checks

## Epistemic labels

- **Confirmed official development error:** unchanged scorer rejects an authorized
  saved prediction or its citation set. It does not necessarily prove scientific
  invalidity of an alternate citation.
- **Verified mechanism:** a source trajectory establishes a specific corruption or
  omission, such as selecting A100 outside the requested rate, or dropping the
  exact parameter passage already stored in the index.
- **Test risk:** observable software/proof/context signal without test gold. Never
  a pseudo-gold label, confirmed mistake, or feedback target for answer editing.
- **Unobservable:** required stage was not logged, or source material alone cannot
  establish scientific entailment. Do not fill gaps with confidence guesses.

DEVELOPMENT_FAILURES.csv contains **136 failing historical versions**, not 136
unique/current errors. Its automated earliest-stage column is deliberately
qualified; the reviewed cases in EVIDENCE_RECALL_ANALYSIS.md take precedence over
keyword heuristics. Historical Boolean/categorical defects are already repaired.

## Stage definitions

1. Retrieval: relevant document/leaf absent from initial candidates; currently not
   provable from selected-context artifacts alone.
2. Candidate/page selection: answer passage exists in index but is absent from
   final source contexts (q243); correct document missing in final selection (q222).
3. Evidence selection/scope: wrong entity, year, metric, operating scenario or
   measurement boundary despite source membership (q133).
4. Operand/table binding: wrong row/column, missing header/footnote, unbound unit
   or quantity; q222 shows diagnosed reference rejection and different denominators.
5. Reasoning/calculation: wrong operator or incompatible scale after correctly
   bound operands. No new corpus-wide confirmed arithmetic rate is established.
6. Abstention: refused answerable development example (q222/q243). Attribute to
   earlier missing evidence when known; do not relax scientific verification blindly.
7. Serialization/citation: correct semantic Boolean encoded False versus 0;
   categorical surplus words (q443/q508/q213/q291, historically fixed). q135 has
   correct value 0 but a different citation set; hidden scientific support is separate.
8. Visual/equation/cross-paper: unsupported layout extraction, missing visual
   operand, or incomplete multi-source scope. Require source-level confirmation.

## Full 317-question test risk census

TEST_RISK_FLAGS.csv preserves one row/ID and multiple overlapping flags:
**163 no-obvious-risk**, **73 unsupported-answer-risk native fallbacks**,
**50 possible false abstentions**, **62 arithmetic/unit issue risks**,
**57 missing-operand risks**, **48 table/header risks**, **3 explicit visual
requirements**, **6 cross-paper-language risks**. Counts are deliberately
non-additive. Many proof issues concern rejected attempts rather than the final
answer; they are not measured calculation failures. No serialization defect was
detected by the existing final-value validator. Broader scope/year/visual failures
can remain undetected; absence of a regex flag is not absence of error.

## Twelve dedicated checks

| Risk | Evidence/status and limits |
|---|---|
| Competition dataset changes | Current test/metadata/Score/index/source hashes match preserved trial protocol; 317 checkpoint hashes match freeze. No live competition-version assertion or hidden-solution access. Future dataset revision must get a new identity, never silently mixed. |
| PDF versions/metadata | Frozen protocol contains original PDF/index/source hashes; targeted oracle nodes retain original doc IDs/pages. Metadata URLs are pinned by CSV validator. External site PDF changes are not detected by local hashes alone. |
| answer_unit hint | Preserved input verbatim; zero direct scorer weight. It cannot prove source unit/denominator. Current proof's source-unit checks remain essential. |
| False abstentions/unsupported answers | Confirmed on eligible historical dev; test has 50 refusals and 73 native fallback risk signals. No hidden false-abstention count. q145 is a genuine two-response source-insufficiency decision, not a failed-request placeholder. |
| Candidate vs post-rerank recall | Earlier candidates are not logged. New diagnostic explicitly reports selected-context recall only. |
| Headers/footnotes/merged cells | q222 original table text contains header and footnote marker; wrong proof source/cells observed. FinQA row prose is navigation, not reliable merged-cell geometry. |
| Cross-document scope/year | Historical CrossPaper/Reconcile subgroup deficits measured; no hidden category rates. Gold doc overlap is not proof of comparable accounting boundaries. |
| Citation/extraneous IDs | Correct official format and pinned URLs validated. q135 and original native confirmation have scorer-reference mismatch. Citing extra nearby papers can reduce precision; never add gold-driven test refs. |
| Range/Boolean contracts | Executed scorer mutations; True/False losses and permissive submitted list syntax documented. Current production serializer already repairs diagnosed Boolean/predicate cases. |
| Provider/model/decoding | 82 original predictions use Sail; 234 later use Wafer; q145 replays two old Sail native receipts and uses two new Wafer proof calls. Any-call counts are Sail=83/Wafer=235 and overlap on q145. Same requested exact OpenRouter model, but provider behavior/quantization may differ; no causal provider accuracy claim. |
| Licenses/dependencies | Three research Git HEADs verified; other sibling folders are source-only snapshots without HEADs. Code/model/license scopes distinguished; missing license forbids copying. No installs/clones/weights. |
| Exposure/contamination | Split 196 dev/49 validation; locked 64 excluded from current audit; 132 permitted, 50 with inspected historical versions. Saved-generation and replay results are exposed, not independent generalization. Exposure manifests cannot certify undocumented human exposure. |

No flags or gold materials from this audit are to be injected into production.
