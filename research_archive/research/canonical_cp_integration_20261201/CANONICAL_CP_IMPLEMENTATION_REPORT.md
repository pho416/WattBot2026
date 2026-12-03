# Canonical Frozen CP implementation and parity

**Verdict: CANONICAL_IMPLEMENTATION_PARTIAL.** The post-retrieval CP packing and exact-vote primitives are implemented and independently tested, but neither a fresh-input canonical Frozen CP profile nor candidate_v2 is wired. No milestone commit was created: the user's commit conditions require the complete verified baseline and then the complete verified v2 profile.

The new `wattbot/cp_context.py` reconstructs the historical recovery-span and visual-evidence insertion, protected placement and request pinning; `construct_cp_from_runtime_inputs` accepts a question, unit, retrieval object and injected renderer/recovery callbacks. `wattbot/cp_vote.py` implements exact adaptive three-vote selection of an intact earliest response and first-response fallback at five. The new code has no runtime import from experiments, outputs or historical runners. It does not itself provide fresh B5/RAFR retrieval, planning, evidence recovery or visual observations.

## Construction parity and limits

On 59 exposed questions disjoint from the 15 protected IDs, saved pre-R intermediate request fixtures, the historical offline R-v2 selector and saved visual records were injected. **59/59** matched the historical assembled request and **59/59** matched the full pinned request, including evidence text, ordering and provider fields. The first run exposed a missing Wafer provider pin on all 59; the explicit pin was implemented and the repeat passed. The initial node identities were actually recorded in 22/59 selected intermediate rows; missing node lists were supplied as empty lists, as in the historical offline replay. Recovered selected node IDs match the historical receipts, but this is not proof of retrieval identity parity. Only four saved visual records were present; missing records are not proof that a fresh visual decision would be empty. Per-case checks and hashes are in `CP_CONSTRUCTION_PARITY.json`; fixture hashes are in the manifest. No final request was substituted for a reconstructed result.

The earliest unresolved construction boundary precedes this passing comparison: authenticated P0 guarded planning, B5/RAFR retrieval, structural/protected packing and fresh visual receipts must be produced from runtime inputs. Historical implementations exist in `repro/post_oracle/guarded_planner.py`, `repro/stage16/fusion_packer_v2.py`, `repro/stage18f/protected_expansion.py`, `repro/post_oracle/selective_recovery.py`, and visual modules, but they are offline orchestration with research paths, external model/index and receipt dependencies. `repro/cp_runtime/STATUS.md` records that fresh retrieval and visual execution were not established and that the historical runner requires injected receipts. A canonical implementation must port and wire those transformations and authenticated dependencies before the current fixture-injection boundary can become a fresh-input profile. The callbacks are not an implementation of those upstream stages. This missing production integration, not a failure of the tested post-retrieval transform, blocks the baseline and v2 milestones.

## Evaluation and tests

The canonical exact-vote primitive replayed the selected sample and stopping count for all 59 saved E5 trajectories. The saved baseline mean official score is 0.9428974979822438; this is historical evaluation, not a newly measured integrated score. Complete canonical candidate_v2 replay coverage is **0/59**, score unavailable. A compatible verifier response for the final locked answer and a completed adaptive trajectory are required for each case; separate component scores cannot establish an integrated score. q029, q052, q176 and q150 remain unresolved.

Focused test command and full summary are recorded in `IMPLEMENTATION_MANIFEST.json`: **19 passed in 1.18s**. These cover the new packing and voting primitives, default profile checks and existing offline assembly/budget tests; they do not establish an end-to-end fresh canonical CP runtime or Layer 2 invocation. No API calls or local inference were performed; reported committed spend remains $0.651491041 under the $0.750 cap.

## Entrypoint, status and checkpoints

Existing native preparation commands (replace the path with a fresh run directory):

```bash
python -m wattbot inference prepare --profile baseline --output outputs/runs/<fresh-run>
python -m wattbot inference prepare --profile candidate --output outputs/runs/<fresh-run>
```

These are native profiles, not Frozen CP + Exact E5. The default remains `candidate`. There is no runnable Frozen CP baseline or candidate_v2 command yet. Branch `main` has no new commits or staged changes. The original 145 status entries are preserved; four new untracked source/test files bring the total to 149. See the manifest for the complete status and hashes. No push or merge occurred.
