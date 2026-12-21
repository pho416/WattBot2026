# archive/

Everything in this repository that is not the final pipeline. Nothing in `src/` imports from here, and `pytest` at the
repository root does not collect it. It is kept so that every reported result can be traced and re-run.

| Path | Content |
|---|---|
| [`candidates/`](candidates/README.md) | earlier submitted candidates: scores, configurations, how to re-run them |
| `repro/` | research-stage code (`stage8d` … `stage18f`, `cp_runtime`, `post_oracle`, …) not used by the final pipeline, plus the 2026-11-18 reproducibility checkpoint and older requirement files |
| `experiments/` | three prompt and model probes from development |
| `research/` | 191 research runs: one folder each with its report and the exact scripts it ran (byte-identical snapshots, not updated) |
| `wattbot_research/` | library modules that did not reach the final pipeline (earlier packers, planners, model APIs, the research-era CLI); `unused/` holds modules nothing imported |
| `tests/` | tests of the archived code |
| [`RENAMES.md`](RENAMES.md) | old module name → new module name, for modules that moved into `src/wattbot/` |

## Running archived code

Archived modules keep their old dotted names (`repro.stage12.recovery` is `repro/stage12/recovery.py`). Put `archive/`,
`src/` and the repository root on the path:

```bash
export PYTHONPATH=archive:src:.
python -m wattbot_research.cli --help         # research-era CLI (inference, cp, stage commands)
python -m pytest archive/tests -p no:cacheprovider -o pythonpath=""
```

Archived code imports the final pipeline under its new names. Code inside `research/` was not rewritten: those folders
record what ran at the time, so their scripts refer to the old layout. To run one, check out tag `pre-restructure`
(the last commit before the reorganization) or the competition tag `wattbot2026-final-0.904`.
