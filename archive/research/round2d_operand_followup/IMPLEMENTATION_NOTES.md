# ROUND2D implementation: bounded native operand follow-up

**Retrieval/retention PASS; overall acceptance HOLD.** A retains Gao with C OFF,
but the complete context is not scope-clean. No paid inference or production
activation. Historical initial candidate lists remain UNKNOWN.

## Exact source changes

- [operand_recovery_queries](../../../wattbot/kohaku_recovery.py#L28): pure
  question/parsed-requirements helper, at most2 queries≤500characters. Numeric
  questions with two named entities or one entity/two explicit scenarios are
  supported; unsupported/ambiguous decomposition returns no new plan. Owner,
  model/version names and role years are preserved. First entity-only query avoids
  overloading retrieval; the other carries its scenario/metric where available.
  Multiple roles cannot consume both queries on the first entity. More than two
  entities fall back without silently dropping a required entity.
- [recover_incomplete](../../../wattbot/kohaku_recovery.py#L234): only an empty
  proof-query plan following insufficiency/rejection can use the new fallback.
  Valid proof-driven queries and exact-rate overrides retain priority. One native
  retrieval invocation, no extra planner or extra proof. Native-search or retention
  timeouts return no additional evidence; invalid provenance fails closed.
- [recover_question_pages](../../../wattbot/kohaku_recovery.py#L61): an optional
  already-retrieved native candidate pool feeds the **existing** lexical ranking,
  parent packing, dedup, byte and request checks. No new selector/critic. Strict
  node ID/text/doc/page/PDF-hash checks, at most2048 candidate-node reads;
  six added packets/32768 added prompt bytes. Paragraph parents remain original
  text; sentence-only footnotes are not mistaken for complete table evidence.
- [KohakuWattBot](../../../wattbot/kohaku_production.py#L91): explicit Boolean
  `operand_query_fallback`, default OFF; controlled scientific/page-recovery
  experiment required. Flag passed through the real production callback and
  recorded when enabled. Existing model, proof evaluator, Decimal and serializers
  are untouched.
- [tests](../../../tests/test_operand_followup.py): generic query, source identity,
  budget, fallback and real scientific-callback fixtures. Synthetic completions
  test wiring, not answer accuracy.

When the new fallback triggers, its **bounded** native pool is returned directly;
the old unrestricted append and fact-bound wrong-source table repair are not also
added. This changed branch is explicit, not a covert table-verifier improvement.
Non-triggered paths remain unchanged; q243/q133 preserve their valid recovery plans.

## Existing mechanisms reused

Read the completed ROUND2C evidence chain, pipeline trace, source-function mapping,
comparison matrix and offline plan. Reused native `RAGPipeline.retrieve` /
`KVaultNodeStore.get_context`, `planning.analyze`, existing scope requirements,
the existing page rank/packer and optional `ScopeSelector`. IRCoT inspiration is
bounded question-directed retrieval control flow, **not** its generator/client or
trained-model integration. No new repository review, clone, dependency or weights.

Native candidate examination is not an eight-document corpus tree scan: candidates
already come from≤2 native queries/k16/depth-one parents. Existing eight-root
hierarchy scan behavior is unchanged on the old path; final added evidence still
uses≤6 packets/pages. No root traversal over the122-PDF corpus was introduced.

## Controlled replay

Seven exposed permitted IDs: q222,q243,q133,q338,q135,q213,q291. Split exclusion
checked before accessing their permitted label fields. Same first saved **B proof**
and original context per question across B/C/A/A+C. B/C old retrieval results are
replayed; A's q222 native retrieval was freshly executed once on a byte-identical
index copy, then shared. No paid query planner/completion; dummy key and a
fail-on-every-LLM-call transport. CPU with existing offline Jina cache; no download.

An initial harness run stopped on an accepted case's `recovery_trace=None`.
The harness was corrected and resumed using its saved fresh native result: **no
duplicate dense searches**. Initial/resume logs remain. Test fixture closure and
multi-role edge cases were corrected before the final frozen-source suite.

## Result and limitation

q222 A: raw rank14→expanded table position40→added packet1→complete-context
packet45. Correct table/header/footnotes and both reported operands retained;
20551 added prompt bytes,6 added packets, original PDF page21/SHA.
No C dependency. A+C also retains it but introduces more off-scope tail evidence.

The original wrong-model packets remain at complete-context positions11/12;
neither scientific binding nor answer correctness is newly proven. The packer also
fills unused slots with unrelated inference/reference paragraphs. Therefore the
mandatory retention subgate passes, but **full scope-safety acceptance does not**.
Do not promote or call the API merely because the target is present.

Source hashes and preserved artifacts: [SOURCE_CHANGE_MANIFEST.json](./SOURCE_CHANGE_MANIFEST.json).
Rollback: keep all flags OFF; reverse only the listed helper/optional-pool/flag
changes and new test file if needed. Do not reset Git, overwrite old receipts,
alter predictions/index or repin production acceptance to these experiments.
