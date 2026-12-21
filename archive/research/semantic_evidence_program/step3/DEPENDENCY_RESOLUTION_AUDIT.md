# STEP 03 KohakuVault dependency resolution audit

## Scope and authorization

The user explicitly authorized `kohakuvault==1.1.0` in the dedicated `wattbot2026` environment, contingent on matching the historical runtime and avoiding replacement of critical packages. No shared Conda environment was touched.

## Source and API verification

- The pinned local KohakuRAG checkout is `references/upstream/kohakurag`, commit `f3d27c8d24616b75508795766355632640979e5b`.
- Its `pyproject.toml` declares `kohakuvault>=0.7.1`, `openai>=2.8.0`, and `einops`.
- The historical runtime freeze records `kohakuvault==1.1.0`, `openai==2.29.0`, `httpx==0.28.1`, `pydantic==2.12.5`, and `einops==0.8.2` in `outputs/research/linux_migration_20261115/runtime_freeze.txt`.
- The historical backbone audit reports that `kohakuvault==1.1.0` exposes `KVault`, `TextVault`, and `VectorKVault`; version 0.7.1 did not expose the imported `TextVault` API.
- The installed `kohakuvault` package reports Apache-2.0, version 1.1.0, and a NumPy dependency. The existing NumPy 2.4.6 satisfies that requirement.

## Installation and package impact

The authorized exact KohakuVault wheel was installed with dependencies disabled because its only runtime requirement (NumPy) already existed. The Kohaku package then exposed the pinned source's eager OpenAI and cached Jina import requirements. The exact historical pins were installed as additions only: `openai==2.29.0` with its missing frozen dependency closure, and `einops==0.8.2`. They are direct pinned-source/runtime requirements; no provider call was made.

Post-install verification with the dedicated interpreter:

| Package | Installed version | Result |
| --- | --- | --- |
| kohakuvault | 1.1.0 | `KVault`, `TextVault`, `VectorKVault` imports pass |
| openai | 2.29.0 | Canonical Kohaku package import dependency available |
| httpx | 0.28.1 | Historical runtime pin |
| pydantic | 2.12.5 | Historical runtime pin |
| einops | 0.8.2 | Historical runtime pin; cached Jina model imports |
| numpy | 2.4.6 | Unchanged |
| faiss-cpu | 1.13.2 | Unchanged |
| sentence-transformers | 5.1.2 | Unchanged |
| transformers | 4.57.6 | Unchanged |
| torch | 2.9.1+cpu | Unchanged, CPU-only |
| pymupdf | 2.1 | Unchanged |

`python -m pip check` reports `No broken requirements found.` No dependency was installed during the final audit itself.

## Retrieval dependency conclusion

`kohakuvault` was required by the pinned native store used by the recovery adapter and the normal live Kohaku retrieval path. The pinned `RAGPipeline.retrieve` path now executes from the dedicated environment against a temporary copy of the immutable index. The preexisting cached Jina model loaded in offline mode. The model-backed planner and `run_qa` were not invoked; provider requests were zero.

The import blocker is resolved. This does not by itself establish successful missing-bridge recovery or semantic model inference. See [REAL_KOHAKURAG_RECOVERY_RECEIPT.md](./REAL_KOHAKURAG_RECOVERY_RECEIPT.md).
