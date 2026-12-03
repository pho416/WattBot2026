# ROUND2E decision: partial source-constraint improvement; HOLD

- **Correct source roles distinguished? Partly.** Exact source identity recognizes
  Gao Gemma2/BLOOM and distinguishes the incompatible Gemma2B+9B row. Complete
  correct numeric/column/footnote binding has not been demonstrated.
- **Wrong-model operands rejected? Yes.** Saved131/30 proof and the analytical
  line-bound variant on fixed A context are rejected despite valid baseline
  arithmetic/source membership. Citation-suffixed BLOOM labels also become
  unresolved; do not misdescribe that as a different BLOOM model.
- **q243/q133 preserved? Yes in saved-proof rechecks.** q243's initial caption false
  rejection was fixed generically; its6100000000 value/citations stay unchanged.
  q133's H100/rate proof remains valid under existing checks. Six non-q222 saved
  accepted proofs remain accepted. q338 is outside numeric scope and remains wrong
  historically; no benchmark-name-specific fix.
- **False rejection/over-abstention?** No remaining rejection in that tiny accepted
  cohort, not proof of zero regression. Flat tables, attached footnotes and
  citation-labeled rows remain unsupported. Opt-in unresolved failures raise a
  recorded source-evidence error rather than silently returning a native answer
  or fabricating an abstention. Real coverage/abstention impact remains unknown.
- **Ready for paid A+verification pilot? No.** Correct Gao denominator50.5a fails
  the unchanged numeric parser before verification; flat column association is
  unresolved. Both baseline and candidate reject the correct-source oracle proof.
- **Accuracy/WattBot Score?** No new LLM answer correctness, citation F1, abstention
  or official Score measured.448 offline tests pass; this is not answer accuracy.

## Precise next gap, not another RAG survey

Investigate a **separate source-fidelity experiment** using existing original-page
table/geometry tools: generically associate footnote/citation markers with original
numeric cells and row identities, retain selected header/row/footnote provenance,
and prove usable operands in the unchanged bounded context. Do not normalize50.5a
or BLOOM11 by ad-hoc label/value exceptions or rewrite source text. Existing
PyMuPDF/table receipts are available; no new weights/index rebuild is justified.

Correct source role checks are useful, but cannot repair an unvalidated numeric
token or ambiguous column. Do not automatically implement that next mechanism,
another selector, semantic critic, prompt change or broader reranker.

## Freeze and delivery

New feature `source_operand_verification` remains OFF in production; A/C flags also
remain OFF. Original CSV/all317 checkpoints,122 PDFs/native index, Score.py and
historical ledger bytes preserved. No paid calls, retrieval/model inference,
protected-label use, Kaggle, reindex, downloads or Git-destructive operation.

See [root cause](./SOURCE_BINDING_ROOT_CAUSE.md),
[implementation](./IMPLEMENTATION_NOTES.md),
[offline outcomes](./OFFLINE_REGRESSION_RESULTS.csv),
[tests](./OPERAND_BINDING_TESTS.md),
[context verification](./CONTEXT_WINDOW_VERIFICATION.md) and
[deferred paired plan](./PAIRED_PILOT_PLAN.md). The proposed$0.25/8-request ceiling
is not an approval request while gates remain HOLD.
