# Final decision: B promoted locally

**Status: `COMPLETED_AND_SCORED_PROMOTED_B`**

The frozen 20-question A/B run completed with 60 successful provider requests, no failed or unresolved attempts, and $0.052178204 in actual charges. The unchanged official scorer measured A at 0.8000 Official Score, 16/20 accuracy, and 0.75 Citation F1; B measured 0.8475, 17/20, and 0.80. Paired outcomes were one B win, zero A wins, and 19 ties; neither arm produced an incorrect nonblank answer, and B introduced no regression from a correct A answer.

Under the user's predefined conditional promotion authorization, the local `candidate` now enables only the frozen Stage 9 answer-contract prompt clarification and Boolean serializer. Canonical Dense retrieval and all other candidate settings remain unchanged. The candidate was backed up before promotion and its manifest binding, focused tests, and no-provider submission-path smoke were verified.

The measured result is a small directional improvement, driven by q381's abstention-to-correct-Boolean recovery. It is not evidence of broad generalization. No push, deployment, or submission was performed. See `COMPLETION_REPORT.md` for the request-bound diagnosis, hashes, accounting, test command, and run artifact references; see `CANDIDATE_PROMOTION_REPORT.md` for rollback instructions.
