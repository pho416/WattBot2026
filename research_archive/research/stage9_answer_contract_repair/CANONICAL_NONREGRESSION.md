# Canonical non-regression

- `configs/inference/baseline.json` and `configs/inference/candidate.json` were not edited.
- CLI default remains `candidate`; Stage 8D/8F evidence options are not enabled by the new profile.
- `answer_contract_candidate` copies the baseline native retrieval feature settings; its only config deltas are profile/scope metadata and the two versioned answer-contract opt-ins.
- Canonical prompt construction still returns the original base system prompt byte-for-byte when no task contract is supplied. The original user template, additional-info object, answer JSON schema, evidence list/order, retrieval query and citation IDs are unchanged.
- Canonical serializer default keeps the prior start-anchored Boolean classifier. Embedded Boolean-marker recognition is enabled only by the new profile.
- `Score.py` was not edited. SHA-256: `73f3099ae1e680f71abddc5be8a6fd462c693ad021289acf3022f261c7edd5c4`.
- Historical Stage 8C/8D predictions and receipts were read-only; the replay writes a separate Stage 9 artifact.

A mocked execution of the actual `kohaku_live.answer` path confirmed identical question, user template, additional info, evidence nodes and citation output between the baseline and challenger; only the challenger system prompt has the appended contract. It used a local mock response and made no provider call.
