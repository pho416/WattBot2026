# Fresh q410 visual + CP construction + mocked e2e (2026-12-01; zero paid calls)
- Qwen3.5-9B c2022362… restored (19.33 GB, 4 shards SHA-256 verified vs download metadata); venv torch 2.7.1+cu118 / transformers 5.3.0; CUDA OK (8x RTX 2080 Ti, cc 7.5).
- Fresh V1 q410 (97 s, 3 idle GPUs): evidence JSON and raw output text BYTE-IDENTICAL to the historical receipt (same revision, image sha, figure wpf2026::p2::xref4); 20 observations, 2 relations.
- `wattbot cp build` with frozen B5 config (depth-192, R1-C, protected expansion 4000 B): final CP request sha256 ff69ea3c5ee0acb1781ab6ee3473063f764d5834379a0687e7bc7e61018acf92 == historical cp_unpinned_sha256 (EXACT). Without the B5 config the build gave ada7ee72… (config mismatch) -> now wired in repro/cp_runtime/frozen_b5.py.
- Mocked e2e on the real q410 request, one process per profile: frozen_cp and candidate_v2 each 4 calls (P0 + 3 M1; Layer 2 skipped: single citation), all reservations settled (committed 0.000008, unresolved 0), P0 reasoning omitted, M1 reasoning medium, visual present.
- Note: two builds in one Python process trip the existing "fresh CLI process" contract; run one profile per process.
