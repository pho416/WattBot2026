# Hierarchical localization and contextualized group promotion — offline report

## Targeted integration addendum

The subsequent source-authenticated q029 LD/LDW diagnostics and q025/q004 localization are documented in [targeted integration](targeted_integration/INTEGRATION_REPORT.md). The original report and its historical results below remain unchanged.

Offline only: no paid calls, no Qwen inference, no downloads. Frozen CP and Exact Adaptive E5 untouched. q004's unwaived regression, q150's fail-closed behavior and q057's liability (counted once) are unchanged. USD 0.350 cap retained. No Stage 19 / protected questions.

## WP1 — What actually exists (verified in code)

| Capability | Where | Status at the frozen wire |
|---|---|---|
| Strict V2 parser + occurrence/score binding | `qwen_continuous_signal_audit_20261129/offline_policy.py` (`_parse_main`, `_validate_scores`, `promote`), `repro/post_oracle/evidence_prioritization_segmented.py::_segments` | Implemented; reused here. `promote` supports contiguous `atomic_groups`, but its group score is a max over members (the rejected aggregation), so the new builder does not use it. |
| Sentence stitching / protected expansion | `repro/stage18c/sentence_stitching.py`, `repro/stage18f/protected_expansion.py` | Implemented **upstream** on node objects (`doc:sec:pN:sK`, same-paragraph). Not applied to the frozen wire; node ids are not on it. |
| C2 PUE/WUE unit gate, Table Recovery, Child Descent | `repro/stage18c/c2_unit_recovery.py`, `wattbot/stage10a_evidence_recovery.py`, `repro/cp_runtime/assembly.py` (`_apply_rv2_over_base`) | Implemented. Recovery blocks carry a literal `(Selective recovery [...]: node_id, p.N)` marker. None of the six target contexts contains one. |
| Evidence bundles | `repro/stage18c/evidence_bundles.py` | Shadow selection only; not on the wire. |
| Final-wire observer | `repro/stage18a/lineage.py::final_evidence_manifest` | Implemented. On all frozen requests it reports **0 authenticated block→node bindings** and `parent_child_relation: null`. |
| Kohaku source hierarchy | `wattbot/corpus.py::get_context(parent_depth, child_depth)` | Exists, but its output is not retained in frozen request receipts. |

**Hypothetical, not implemented:** producer-authenticated parent ids per emitted block; sentence-boundary spans inside long blocks; any score of a parent+child group.

## WP2 — Fine-grained localization

- **Short emitted blocks are already fine-grained units with their own cached score** (47/100 q029 blocks have a unique wire-literal parent; 21–31 per other context). No score is derived from a parent score.
- Cached sub-block scores: only 5 table-row probes (q029 ×3, q004 ×1, q171 ×1). Question/evidence hashes match their cohort texts. Row text is reconstructed from the wire, not producer-authenticated; only `q029_table_row0` (→ block 99) and q171 (→ blocks 25, 26) are located verbatim in a block.
- **Missing:** scores for sentence units inside long blocks (all six contexts), further table rows/cells, and any scored contextualized group. Per context, 97–230 sentence units in 21–31 long blocks. A CPU upper bound (using the measured 0.0244 s/token) is ~80–250 s per question. GPU154's CUDA driver is down, so this stays CPU-only. Per-question detail is in `FINE_GRAINED_SCORE_COVERAGE.json`.

Paired whole-vs-fine evidence for seed selection (not aggregated, n=2): q029 table block 99 = +0.283 vs its U.S.-Average row = +0.523 (improved); q004 Strubell block 39 = −1.017 vs NAS row = −1.308 (worse). This reproduces the earlier inconsistent result and is **not** evidence that fine-grained scoring improves seed selection. Seed selection and organization are kept separate: all seeds below are fixed.

## WP3 — Context resolution

Rule (`builder.py::wire_literal_relations`): a seed's parent is the *unique other* block with the same `[ref_id]` whose whitespace-normalized body contains the seed body verbatim and is strictly longer. Zero or multiple parents leave the seed alone. No cosine similarity, shared-document inference, or semantic graph.

- **Tier is `wire_literal_byte_containment`, not producer-authenticated.** This is the honest ceiling of the current serialization.
- Table grids (`Pinned-PDF table grid …`) are atomic; headers, units and cells are inside the block, so C = B for table seeds.
- Units/footnote/anchor dependencies beyond containment: none authenticated on the wire, so none are used.
- Horizontal (cross-document) grouping: not performed.

## WP4/WP5 — A/B/C results (seeds fixed; D_token is the existing blockwise proxy)

Seeds come from the existing role store (O/S roles, gold-assisted → mechanism diagnostic only). q025 S1 follows the prior report. q176 has no annotation and is **ineligible**. 15 unique requests were written to `ABC_REQUESTS.jsonl.gz` out of 21 arm instances; identical requests are stored once and cross-referenced via `duplicate_of`.

| Context / seeds | B units → positions | C units → positions | B vs C | Seed→parent token gap B → C | D_token B / C |
|---|---|---|---|---|---|
| q029 S1 {3,60,99} | [3],[60],[99] → 1,2,3 | [3,4],[60,61],[99] → 1,3,5 | differ | 3→4: 5,807 → 72; 60→61: 27,316 → 40 | .2282 / .2462 |
| q004 S1 {1,39} | [1],[39] | [1,2],[39] | differ | 1→2: 991 → 109 | .0509 / .0470 |
| q025 S1 {1} | [1] | [1,2] | **B = C = A byte-identical** (already at front) | 48 → 48 | 0 / 0 |
| q025 S2 {15} Wu control | [15] | [15,16] | differ | 15→16: 4,264 → 49 | .0012 / .0300 |
| q052 S1 {10} | [10] | [6,10] (parent first) | differ | 1,583 → 754 | .0007 / .0036 |
| q052 S2 {6,10} | [6],[10] | [6,10] | **B = C byte-identical** | 754 | .0036 |
| q009 S1 {1,32} | [1],[32] | [1,2],[32,33] | differ | 32→33: 10,299 → 71 | .0028 / .0242 |

- q029: table 99 stays atomic, so the Li table/header/EWIF relationship is unchanged between B and C. C keeps the AWS short sentence next to its parent page block and the Li prose sentence next to its parent (the 60→61 pair, which holds the definition/qualifier text).
- **Cost of C:** it moves more bytes forward (higher D_token for q029, q025-S2 and q009). This is a trade-off, not a free improvement. q025 S2 shows promoting a competitor (Wu) with its parent is costlier than promoting it alone.
- A/B/C preserve identical block multisets and multiplicities; non-promoted relative order is unchanged.

## WP6 — Integrity (all 21 arm instances pass; any violation raises `_Closed` and returns the original request)

Strict reparse of the output; exact block multiset/multiplicity; separator slots identical in place; source tags; instructions and post-instruction/supplemental region byte-identical; table blocks intact; request config and system message unchanged; wire < 256,000 B; local M1 tokenizer messages + 8,192 output tokens < 1,048,576 (serving framing not attested); default-off returns the identical object. See `LINEAGE_AND_INTEGRITY.json` for every seed→parent mapping, group, promoted occurrence and position. Six focused tests pass (`test_group_promotion.py`).

**Exact cache:** `EXACT_CACHE_SEARCH.json` — only the A arms (frozen CP requests) match any saved request/response archive. **No B or C request has an exact match**, so no B/C response can be reused. Local Solver: none operational (CUDA unavailable; no suitable reasoning model, per the prior audit); I did not assume another Solver reproduces M1.

## Outcome classification

- **Verified offline structural improvement:** where C ≠ B, the seed–parent distance shrinks by about 2× to 680× (q052: 1,583 → 754; q004: 991 → 109; q009: 10,299 → 71; q029: 27,316 → 40). The costs are more displaced bytes and, in q029, **worse operand–operand proximity**: seed-to-seed token gaps grow from 72/112/40 in B to 1,117/2,153/1,036 in C (intervening parent blocks), so C trades operand adjacency for source-context adjacency.
- **Unmeasured downstream utility:** all B/C accuracy.
- **Missing localization scores:** sub-block sentences and most rows (WP2).
- **Missing authenticated dependencies:** producer-level node ids/parent ids on the wire; footnote/unit links.
- **Implementation blockers:** none for group promotion of intact blocks. The only blocker is the authentication tier above. If wire-literal containment is not accepted as sufficient, the fallback is the design-only note below. I did not implement both.

## Recommended next experiment (single)

**q029 S1, B vs C only, 2 interleaved samples per arm (4 new M1 calls)**, exact historical A (3 samples, all 10) retained as a labelled baseline. It is the only context where C is materially different from B *and* B/C operand and parent relations are both nontrivial, while table 99 stays atomic. The prior q029 mean was $0.001061 per call, so a forecast of about $0.0042 (not a guarantee). The authenticated per-request reservation applies as before; this needs explicit approval and is not dispatched. A positive or null result would be a directional signal only (n=2 per arm, one question), so a q004/q009 extension should wait.

## Fallback design only (not implemented): non-destructive extractive prefixing

If the containment tier is rejected, emit a fixed-position, clearly delimited prefix naming the seed sentence's verbatim text and its parent `[ref_id]` (no new evidence, no deletions, parent block left in place), so lineage stays explicit. It needs a separate integrity contract, since a verbatim duplicate would break the multiplicity invariant used here.
