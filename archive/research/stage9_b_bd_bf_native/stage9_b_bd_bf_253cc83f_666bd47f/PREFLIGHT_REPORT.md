# Preflight and execution integrity

- Live preflight revision 004: `passed=True` at `2026-11-22T05:38:50.725707+00:00`; route OpenRouter, provider Wafer only, model `deepseek/deepseek-v4.1-flash-1017`, no fallback.
- Source/index/config hashes are frozen in `CONFIG_AND_SOURCE_HASHES.json`; canonical index SHA-256: `3ce039bb8c166f3aa5c306135197d10b2b5dd277b651976801b20ff3e54edc14` (manifest `33b17c7e0e8c75550b83f855e3d6ca671eae12729f1d012be0dfa67044aa180f`).
- Stage 9 candidate hash before/after: `2b3271a52aa9f9b8d5c9823bce4b6a010c65cd019d3ebf5624ae2826c0a51724`; receipt confirms unchanged.
- Scorer SHA-256: `73f3099ae1e680f71abddc5be8a6fd462c693ad021289acf3022f261c7edd5c4`.
- All question/arm serialized requests passed the 256,000-byte guard; live sizes are in `REQUEST_SIZE_AUDIT_LIVE.csv`.
- Offline local retrieval and mocked request assembly completed before paid execution. Real local dense/Jina, BM25, completion and table adapter paths were used. No index rebuild, model download, proof call or answer-verification call occurred.
- Shared planner outputs were frozen and reused across arms per question.
- Prediction freeze `52570f9fdb3251db8122559e78a6ff997b13cc20d1f0cf9183c4f17fcb58c5fc` was recorded before labels; receipt records labels accessed after freeze.
- Focused suite reported in the execution record: 91 passed, exit code 0; executor compilation exit code 0.
- Candidate configuration remained unchanged; no commit or push.

The live preflight captured available shared credit/holds at its recorded timestamp. Later account balance or outside-run ledger changes are not inferred from this historical receipt.
