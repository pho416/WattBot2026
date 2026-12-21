# Legacy requirement files

Historical pins kept so old reports and manifests that name them still resolve. Do not install from them.

| File | What it was |
|---|---|
| `requirements-baseline.txt` | exact versions of the Phase 1 run (Python 3.11, Windows) |
| `requirements-phase2.txt` | Phase 2 dense/ONNX additions |

Current dependencies: `pyproject.toml` (what the package needs) and `repro/migration/requirements-core-linux.txt`
(exact Linux lock used by `scripts/setup_env.sh`). See "Dependencies" in the root README.
