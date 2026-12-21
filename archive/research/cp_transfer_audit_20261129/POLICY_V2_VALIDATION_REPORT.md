# Selective-promotion v2: correctness repair, bounded full-context scoring, ordering validation

Frozen and unchanged: Qwen3-VL-Reranker-2B generic instruction, whole-block scoring, threshold `score > 0`, stable-partition-to-front. v1 (`selective_promotion_policy.py`) is preserved untouched; the repair is the new `selective_promotion_policy_v2.py`. Zero paid calls; no new models; frozen CP / Exact Adaptive E5 untouched.

## WP1 — Defects found and repaired (v2)
| v1 defect | v2 behaviour |
|---|---|
| `rindex` on the answer cue, no uniqueness check | reuses the existing fail-closed `_segments` (exactly one `Context:`, one `Return STRICT JSON`, one cue, ordered, nothing after cue) |
| separators/trailing text glued to the preceding block | block = tag to end of own content; newline run is a fixed slot; non-last blocks must end at `---` or their closing tag, else fail closed; final block is delimited by the validated region boundary |
| disabled path still parsed and rebuilt | disabled returns the original request object immediately |
| enabled failures not fail-closed | any parse, score, binding or integrity failure returns the original request, with the reason recorded |
| embedded source tags could split a block | fail closed |
| scores keyed only by ordinal | bound to occurrence, evidence sha256 (and scope), question sha256, instruction sha256, checkpoint snapshot; non-finite/bool/mismatched scores fail closed; missing scores are allowed (unit never promoted) |
| `hash_set_preserved` name | v1 already compared sorted lists (multiset-safe, tested); v2 checks multiset/multiplicity, slot-identical separators, length, fixed regions |

Observation: cached scores were computed on the block plus its following separator newline, so binding uses an explicit `evidence_scope: block+following_separator`. This is exact, not approximate; all 165 hashes verified.

**First-block semantics.** No existing artifact predeclared first-block preservation. The only such phrase was a stale line in the v1 docstring (already corrected earlier, before any results). The predeclared/implemented behaviour is "promoted units go to the front of the main region", which is kept. It was not chosen using q029's gold outcome.

**Mobility.** Source-tag boundaries establish whole-block serialisation integrity only, not dependency closure. v2 therefore fails closed unless `allow_unverified_closure=True` is passed explicitly (recorded in every report). Table and recovery blocks are not frozen by acquisition mechanism; callers may declare protected occurrences or contiguous caller-authenticated atomic groups (moved intact, max-member score, all members must be scored). The post-instruction region is position-protected (never scored or moved). Under the existing `order_constrained` rules the frozen observer issues no emission receipts, so it would move nothing; v2 is a research variant that makes that assumption explicit.

## WP2 — Verification
`test_selective_promotion_v2.py`: **25 passed** (default-off on malformed bodies; missing/duplicate/embedded cues; duplicate IDs and duplicate evidence multiplicity; unmarked non-evidence between blocks; trailing newline runs; protected regions and atomic groups; missing/invalid scores; binding mismatches; observer structural compatibility and `digest`). All 60 exposed frozen requests parse; q029 and q004 block counts equal the inventory (100 and 65 main blocks). Tests caught two real defects during repair (non-evidence glued to blocks, split embedded tags), both fixed before any ordering result was inspected.

## WP3 — Bounded full-context scoring
Frozen before scoring: q029 (100 main blocks) and q004 (65), 165 inputs, 3,600 s / 24 GiB limits. q004 serves as both the recovery-rich context (31 `unresolved`-origin main blocks) and the regression control, so two contexts were used. **Coverage 165/165, 0 invalid, no truncation**, single resident model. The 11 blocks overlapping earlier cached scores were re-scored by the job (it did not read the cache) and matched exactly (max abs diff 0.0). Total scoring time 2,215 s, mean 13.4 s/block (max 174 s for a 10 kB table), peak RSS 12.8 GiB.

## WP4 — Ordering validation (`WP4_ORDERING_VALIDATION.json`)
| | q029 | q004 |
|---|---|---|
| eligible-set coverage | 100/100 | 65/65 |
| positive scores (>0) | 30 (30%) | 11 (17%) |
| promoted units | 30 | 11 |
| Kendall distance (discordant pairs, normalised) | 865 (0.175) | 199 (0.096) |
| mean abs token displacement, all / promoted / non-promoted | 10,188 / 16,359 / 7,543 of 43,719 total tokens | 1,928 / 9,899 / 304 of 28,754 |
| max non-promoted ordinal shift | 29 | 9 |
| non-promoted relative order, post-instruction bytes, default-off bytes | preserved / identical / identical | preserved / identical / identical |
| fail-closed triggered | no | no |

**q029 named evidence** (Qwen rank of 100 → position): Li table 3.142 block (score +0.28, rank 16) 98 → 29, promoted; AWS 0.18 short (+0.80, rank 3) 2 → 1 and long page block (+0.80, rank 2) 3 → 2, promoted; Li prose 3.1 short (+0.03, rank 30) 59 → 22 and long (+0.43, rank 12) 60 → 23, promoted; Talukder hydro-excluded 1.8 L/kWh blocks (−0.62, rank 73; −0.28, rank 52) 29 → 52 and 91 → 92, **not promoted**. So the three operand evidence items are promoted and the competing Talukder measurement keeps its relative place, which is a result of the frozen rule, not tuned to reproduce the historical permutation.

**Table and recovery movement.** Tables: q029 2 of 17 table-like blocks promoted, q004 0 of 5 (the Strubell operand scores −1.02, so the known q004 weakness persists; q004's unwaived regression is unchanged). Recovery-origin: the 3 q029 recovery blocks and q004's 3 `selective_recovery_other` blocks sit in the post-instruction region and were not scored or moved, so they stayed protected by position (recovery movement is therefore not demonstrated). q004's 31 `unresolved` blocks were fully scored; 4 were promoted.

**Predeclared gates** (`WP3_PREDECLARED_READINESS.md`): coverage complete — pass; structural integrity — pass; excessive-movement gate (>50% eligible) — not triggered (30% and 17%).

**Cost.** Measured 13.4 s/block, so 4,417 blocks is about 16.5 CPU-hours at this load (4 threads, shared host), i.e. roughly 20–25 minutes per context; model load is seconds from the local cache. A GPU is not used or authorised. This is sampled scoring coverage of two contexts, not a global ranking.

## Readiness decision
**Conditional GO to request authorisation for one bounded matched native-M1 screen** on q029 and q004 only; prepared, not run: `WP4_PREPARED_REORDERED_REQUESTS_NOT_RUN.jsonl.gz` (original and reordered canonical hashes recorded). The caveats below must be accepted explicitly in that authorisation:
1. Dependency closure is **unverified**; only whole-block serialisation integrity is established.
2. Movement is large in q029 (30 promotions, 17.5% of pairs reordered, about 23% of its tokens displaced on average), so this is not literally "minimal"; no cap was added because the threshold and rule are frozen. Passing the predeclared gate does not show the movement is benign.
3. Two contexts cannot support a general claim, and q004's regression and Strubell miss are untouched. q057's liability remains carried forward unchanged.
4. Native M1 is only an initial screen; any promotion requires a separate matched evaluation under the unchanged Exact Adaptive E5 policy, with CP + Exact Adaptive E5 kept as default and fallback.

No downstream improvement is claimed.
