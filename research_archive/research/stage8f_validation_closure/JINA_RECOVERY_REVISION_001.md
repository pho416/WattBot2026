# Jina cache-resolution repair ? revision 001

The earlier closure preflight set `HF_MODULES_CACHE` to an empty run-local temporary directory. Transformers therefore could not resolve `configuration_xlm_roberta.py` and `modeling_lora.py`, although the authenticated modules used in the successful pilot still existed in that pilot's cache. This was a cache-resolution regression, not evidence that those files were deleted.

The corrected runner validates the prior cache and pinned asset manifest before selecting it. Jina model revision: `ab036b023d30b4d1138c4c3bfa9f0c445ab455d6`; dynamic code commit: `bd55a5ec8e6c0fb1d6c26efb4b6a4a74ce8a88d3`. The runtime attestation resolves 22 source/model assets; the 10 loaded inference module SHA-256 values match the authenticated pinned source files. The embedding probe and index dimension are both 1024. HF hub, Transformers, and datasets offline modes remained enabled; no network or download was used.

A subsequent local runner import defect (`fts5_or_query`) was corrected. The focused selection correction is documented in `IMPLEMENTATION_AND_TEST_REPORT.md`. No canonical index/profile, frozen run, or historical experiment receipt was modified.
