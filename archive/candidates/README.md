# Earlier candidates

The final pipeline (`configs/pipeline.json`, profile `final`) is the configuration submitted as `candidate_v2`. The
candidates submitted along the way:

| Public score | Candidate | File (sha256 prefix) | What changed |
|---|---|---|---|
| 0.843 | early baseline (2026-11-16) | `frozen/submission_lineage/submission_early_20261116.csv` | first full submission |
| 0.889 | `candidate_v2` live run | (raw run; not kept as a CSV) | the pipeline in `configs/pipeline.json` |
| 0.897 | partial regeneration A | `frozen/submission_lineage/submission_0.897_91cca9ee.csv` (`91cca9ee`) | EviRAG-derived selective regeneration of the answer stage |
| 0.899 | partial regeneration B | `frozen/submission_lineage/submission_0.899_dfa69a78.csv` (`dfa69a78`) | as A, different selection |
| 0.904 | final | `frozen/submission_final_20261203/submission_final.csv` (`d7673bcd`) | 0.899 + two figure-recovered answers + comparator rule |

The private leaderboard score of the final file is 0.932 (top 10). The lineage of the final file is in
`frozen/submission_final_20261203/PROVENANCE.md`, and `python -m wattbot finalize` rebuilds it from the frozen
per-question predictions.

## Configurations

`authoritative_pipeline_20261201.json` is the configuration registry used during the competition. It has two
profiles:

| Profile | Fingerprint | Now |
|---|---|---|
| `frozen_cp` | `96e80359` | the accepted baseline before the six challenger components; code removed from `src/` |
| `candidate_v2` | `7c9078d4` | renamed `final`; fingerprint `fcd6d7be` |

A fingerprint is the hash of the resolved configuration including the profile name. Renaming the profile changed the
fingerprint and nothing else: `tests/test_pipeline_config.py` checks that `final` resolves to the same configuration
(hash `c15bbc51…` without the name). The archived registry still resolves to the old fingerprints:

```bash
python -c "
from wattbot.pipeline import config as pc
r = pc.load_registry(pc.REPO / 'archive/candidates/authoritative_pipeline_20261201.json')
for p in r['profiles']: print(p, pc.resolve_effective_config(p, registry=r)['fingerprint'][:8])"
# frozen_cp 96e80359
# candidate_v2 7c9078d4
```

## Re-running an earlier candidate

`src/` runs only the final profile. To run `frozen_cp`, or the 0.897/0.899 regeneration passes, check out the code as
it was:

```bash
git checkout pre-restructure                 # last commit before the reorganization (same code as the competition)
python -m wattbot cp run --profile frozen_cp --input IN.json --out runs/frozen_cp --cap-usd 0.05 --live --i-authorize-paid-calls
```

The regeneration code of that period is `repro/cp_runtime/answer_regen.py` and `unified_regen.py` (also in
`archive/repro/cp_runtime/` here) and `evirag_retrieval_regen.py` (now `wattbot.pipeline.role_retrieval_pass`). The
evidence-completion pass that produced the final file is `wattbot recover`. Live runs are stochastic: a re-run
reproduces the procedure, not the same file.
