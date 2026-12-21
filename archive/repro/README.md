# repro/

Runtime and stage code for the production pipeline and the research stages.

| Path | Content |
|---|---|
| `cp_runtime/` | production runner (`run_profile`, `submission`, `pipeline_config`, `profiles`, regeneration modules) |
| `stage*/` | stage implementations; production uses stage8d, 8f, 9, 11a, 12, 13, 14_gave, 14_rafr, 15, 16, 17, 18a–18c, 18f |
| `migration/` | Linux environment pins (`requirements-core-linux.txt` is the exact lock used by `scripts/setup_env.sh`) |
| `local/`, `scripts/` | local helpers and verification scripts |
| `legacy/` | historical requirement files |
| `checkpoint_20261118/` | manifests and receipts of the 2026-11-18 reproducibility checkpoint |
| `receipts/` | run and audit receipts |
| others | research-only experiment code |
