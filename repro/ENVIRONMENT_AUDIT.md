# Environment audit

Captured on GPU154 on 2026-11-18 using the dedicated WattBot interpreter. Metadata collection and pip freeze exited 0. No packages were installed or changed.

| Property | Actual observation |
| --- | --- |
| Operating system | Ubuntu 20.04.6 LTS (Focal Fossa) |
| Architecture | x86_64 |
| Kernel | 5.15.0-126-generic |
| Python | CPython 3.11.18 |
| C library | glibc 2.31 |
| CPU | Intel(R) Xeon(R) Silver 4210 CPU @ 2.20GHz |
| Conda CLI/version | Unavailable on PATH, current CLI version UNVERIFIED |
| Installed Conda records | 32 |
| Installed pip distributions | 68 |
| Torch | 2.9.1+cpu |
| Optional litellm / paperqa | Absent in metadata |

## Records and portability

[RUNTIME_MANIFEST.json](RUNTIME_MANIFEST.json) contains observed package versions, Conda builds, public URLs and available package checksums. [pip-freeze-linux.txt](pip-freeze-linux.txt) is the actual sanitized pip freeze audit record. Editable paths and direct package URLs were withheld or normalized.

[conda-explicit-linux.txt](conda-explicit-linux.txt) reconstructs the Conda foundation from installed conda-meta JSON. A conda list/export command was unavailable. Pip-installed distributions are recorded separately.

[requirements-repro.txt](requirements-repro.txt) is a pinned direct/runtime/test candidate for Linux x86_64 and WSL2, including the official CPU Torch extra index. Transitive installation resolution on a new machine is NOT YET VERIFIED. The pip freeze is audit evidence. Install local WattBot from this checkout, avoiding an unrelated wattbot distribution from PyPI.

[requirements-minimal.txt](requirements-minimal.txt) proposes a smaller Level A package set. Clean minimal installation has not been executed. [environment-linux.yml](environment-linux.yml) is the portable Conda/Python candidate, distinct from the exact installed Linux record.

The existing pyproject.toml requests torch, sentence-transformers, transformers, faiss-cpu, parsing packages, numpy, pandas and psutil. Its test extra requests pytest. Its ONNX extra is optional. The existing requirements.txt includes the ONNX extra.

Native retrieval additionally requires pinned KohakuRAG, kohakuvault 1.1.0, openai 2.29.0 and einops plus external assets. Installed libraries do not establish a configured semantic model.

New environment exports omit the original prefix and cache paths. Historical scientific reports retain their original provenance paths and dates.
