# Qwen-Based Global Evidence Reranking Development — WP1–WP5

Candidate scorer selected per the accepted transfer audit: **Qwen3-VL-Reranker-2B, frozen generic instruction (arm C)**. No further instruction tuning, no new model. All work below is offline, CPU, zero paid calls, no unrestricted scoring run.

## WP1 — Actual evidence-level results underlying 0.944

Primary metric = within-question pairwise S/O (answer-bearing/operand) vs H (hard negative), common-subset, n=18 comparisons across 6 questions that have both an S/O and an H candidate (q025/q171 have no H candidate and contribute 0 comparisons to this count, not misses). Ties counted at 0.5; none occurred for C. 17 wins, 1 loss → 0.944.

Full per-question ranked scores (role, C-score):

- **q029** (water ratio): `O +0.80` (Amazon WUE short), `O +0.80` (Amazon WUE, long block), `C +0.56` (Han 0.14 L/kWh, different scope — never scored as error), `O +0.28` (Li table, 10,285 chars), `O +0.03` (Li prose, short), `H −0.81` (Bolaos Table 5). All 4 operand candidates outrank the hard negative; the competing-scope candidate sits mid-table, not displaced below the negative.
- **q004** (five-cars 40x): `S +1.84` (direct sentence), `C +0.59` (Patterson 88x, different ratio), `H +0.57` (five-cars narrative, no figures), `O −1.02` (Strubell NAS table row, the operand), `H −1.10` (Morrison long block). **This is the one loss**: the Strubell operand scores below both hard negatives.
- **q052 / q183** (image-generation energy): all 3 S candidates (short prose ×2 forms, long prose+table) rank above the competing per-model-worst statistic (C) and both hard negatives, in both questions.
- **q025 / q171**: direct sentence ranks above the plausible-competing statistic in both; no H candidate present, so these 4 pairs are descriptive only and do not enter the 18-pairwise count.

Tie treatment: none at 1e-6 tolerance in this cohort. Shared failure: only q004's Strubell operand, identically in arms C and D (17/17 agreement elsewhere). This is a sampled-candidate-set result (5–7 hand-picked blocks per question out of 63–103 on the full wire), not a full-context rank — restated from the prior audit, not re-derived here.

## WP2 — Bounded structured-evidence scoring (max-of-spans vs whole-block)

Frozen before scoring: 3 structured groups beyond q004 — q029's Li water table (whole block, role O, 10,285 chars) split into 3 header-retaining rows (U.S. Average / Arizona / Virginia); q004's Strubell table (the known failure) split into 1 header-retaining row containing the NAS figure; q171's AGL state-permitting table split into 1 header-retaining row (Indiana). Aggregation rule frozen in advance: **max of member scores**, using the already-selected Qwen generic instruction only (no instruction tuning). 5 new Qwen calls, all `status: ok`, no truncation.

| Group | Whole-block C score | Max-span C score | Change |
|---|---|---|---|
| q029 Li table (O) | +0.28 | **+0.52** (U.S. Average row) | improved, still > the q029 hard negative (−0.81) |
| q004 Strubell table (O, the known failure) | −1.02 | **−1.31** (NAS row) | **worse** — still below both hard negatives |
| q171 AGL table (S) | not previously scored whole | +0.11 (Indiana row) | n/a (no whole-block baseline in the 32-pair cohort) |

Per the frozen rule ("if structured scoring provides no consistent advantage over whole-block scoring, retain the simpler whole-block objective"): the result is **inconsistent** — it helped q029 and made the known q004 failure worse. **Decision: retain whole-block scoring.** Isolating the Strubell NAS row from its surrounding table/paper context removed signal rather than adding it, which is informative about the failure mode (see WP3/WP5) but does not justify adopting sub-block scoring.

## WP3 — Source-native grouping feasibility

Inspected `repro/stage16/fusion_packer_v2.py` (dedup/packing), `repro/post_oracle/prompt_placement.py::relocate_post_cue_evidence` (post-cue boundary), and `WIRE_BLOCK_INVENTORY.json`'s existing per-block metadata (`placement`: main vs supplemental-after-output-instructions; `origin`: `visible_in_b5_base` / `child_descent` / `selective_recovery_other` / `unresolved`).

Findings:
- The **only producer-authenticated atomic unit at the current wire-emission boundary is the whole `[ref_id=...]` block**. No table-row-level, sentence-window-level, or other sub-block structured object is tracked upstream of final wire text by the inspected interfaces.
- Therefore the row-level spans used in WP2 are **reconstructed from final wire text**, not an authenticated producer object — explicitly a bounded diagnostic probe, consistent with the constraint not to treat this as a production grouping unit. WP2's own result (inconsistent gain, one regression) independently supports not building on it.
- Classification for WP4, using only existing authenticated tags:
  - **Independent, movable units**: `placement: main` blocks — the unit this policy moves.
  - **Protected / must-remain-in-place**: `placement: supplemental_after_output_instructions` (post-cue) blocks — `relocate_post_cue_evidence` already fixes their position relative to the cue; this policy does not touch them.
  - **Unresolved**: `origin: child_descent` / `selective_recovery_other` blocks carry recovery provenance but no further internal substructure; they are movable as whole blocks like any other `main` block, but this dry run (q029) happened to contain none in its scored subset, so recovery-group movement is **not yet demonstrated**, only classified as in-scope.

No new metadata infrastructure was added; no producer code was changed (scoring coverage did not justify it — see WP5 gate).

## WP4 — Minimum-perturbation selective-promotion policy

Implemented as a standalone, non-wired research artifact: `selective_promotion_policy.py` (not placed under `repro/`, not imported by any live request path).

- **enabled=False by default**; the disabled call returns the body unchanged (verified byte-identical below).
- Moves only whole `main`-placement blocks; a block moves only if a cached score is supplied for it — no guess-based movement for unscored blocks.
- Eligibility: `score > 0` (positive yes-vs-no log-odds from the model's own output), a generic frozen threshold fixed **before this or any dry run**, not fit to reproduce q029's historical successful permutation (which is a different, already-logged ablation in `component_position_localization_20261128/`, untouched here).
- Movement is a **stable partition** (eligible-scored blocks → front of the main region, in their original relative order; everything else keeps its original relative order after them) — not a full sort, per instruction.
- Deterministic and QID-independent: only the caller-supplied `{ordinal: score}` dict and the frozen threshold drive the outcome.

**Bug found and fixed before any dry run was reported**: an initial version split blocks using the existing cross-reference `BLOCK_RE` alone, which matches only each block's own content and not the 1-byte newline separator preceding it — reassembly silently dropped 103 bytes (one per block) on the q029 wire. Fixed by defining each movable span as a block's content plus its trailing separator (one atomic unit), restoring byte-exact reconstruction. This is the kind of parser-boundary fragility already flagged qualitatively in `COMPONENT_LOCALIZATION_REPORT.md`; here it was caught by an explicit length/byte-exactness check before being used for any claim.

## WP5 — Offline verification (dry run: q029 only)

q029 is the only one of the 7 cohort questions with more than 2 whole-block-scored `main` ordinals from the cached 32-pair run, so it is the only wire this policy can be meaningfully dry-run against. Full results in `WP5_DRYRUN_q029.json`:

| Check | Result |
|---|---|
| Scoring coverage | 6 / 103 main blocks scored (5.8%) |
| Movable-group coverage | 5 of those 6 are score-eligible (score > 0) and promoted; 1 (the Bolaos hard negative, score < 0) stays in place |
| Changed requests | 1 (q029) — the only wire with enough coverage to run the policy at all |
| Movement beyond rejected-Salience baseline | Not compared — the rejected Salience policy (`evidence_prioritization.py`, HOLD, not frozen CP) was not re-run here; this is a gap, not a claim of superiority |
| Movement involving table/recovery evidence | 1 table block moved (q029 Li table, ordinal 98, −94 positions); 0 recovery-origin blocks were in the scored subset, so recovery-group movement is unverified, not confirmed safe |
| Displacement | Promoted blocks moved −2 to −94 ordinal positions; **every non-promoted block moved by at most 5 positions** (net effect of 5 promotions vacating their old slots) — consistent with "minimum perturbation" |
| Hash/content integrity | `hash_set_preserved: True` — identical multiset of block texts before/after, no loss or duplication |
| Byte-exact default-off equivalence | `disabled_identical_to_body: True` |
| Length preserved (enabled) | `True` (166,813 chars both before and after) |
| Runtime | 0.036 s (pure string/dict operation, no model inference in this step — scores were pre-cached) |

**Gate assessment**: the mechanism is demonstrated correct and safe on the one wire where it could be exercised at all, but **scoring coverage (5.8% of one wire's blocks, 1 of 7 cohort wires exercised, 0 recovery-origin blocks moved) is far too sparse to support a claim of a validated, structurally-safe full-wire ordering policy**, and this was true by design — WP5 explicitly forbids an unrestricted 4,417-block scoring run, so this sparsity is the expected, correct outcome of staying inside that constraint rather than a defect to be papered over.

## Decision: HOLD for matched native/Adaptive-E5 evaluation

- **GO** stands for the underlying signal (Qwen generic over Jina/salience on real CP evidence — unchanged from the prior audit).
- **HOLD** on proceeding to native M1 / matched Adaptive-E5 evaluation of the ordering policy itself. The policy mechanism (WP4) is implemented, deterministic, default-off, byte-exact when disabled, and minimum-perturbation when enabled — but it has only been exercised on 1 of 7 cohort wires at 5.8% block coverage, with zero recovery-origin or supplemental-region movement demonstrated. Promoting to a matched evaluation now would mean evaluating a policy whose safety on recovery blocks, supplemental placement interaction, and broader coverage is unverified, not merely under-sampled.
- **Next bounded step** (not run here, requires separate authorization per the no-broad-sweep constraint): extend whole-block (not structured) Qwen-generic scoring to the remaining `main`-placement blocks of a small, predeclared set of wires (e.g. the same 7 cohort questions, full `main` region only, still far short of 4,417), specifically including at least one wire with `child_descent`/`selective_recovery_other` blocks, before re-running WP5's integrity checks at that wider coverage and only then considering a matched M1/Adaptive-E5 screening run.

No paid calls. No instruction tuning. No new Reader/selector/verifier. No metadata infrastructure added. CP and Exact Adaptive E5 untouched and not invoked. q004's unwaived regression preserved as-is (not newly explained; the structured-scoring result in WP2 adds a data point — isolation makes it worse, not better — but does not resolve or waive it). q057's liability: carried forward unchanged, referenced here exactly once, no new exposure.
