# Fresh native retrieval A/B proposal

## Frozen cohort

The proposed cohort has 24 questions. `PROPOSED_NATIVE_AB_COHORT.json` SHA-256: `024405bb092faf290e51e741b0c4387bbfdb3b2d47dba69a2c2d1c8fe4b18670`. The deterministic selection is from development question IDs not found in recorded prior experiment CSV question-ID columns or cohort manifests. It reads only IDs, question text and declared `answer_unit`; reference-answer fields are not used. The existing 12 Stage 8C questions and recorded Stage 7/8 question IDs are excluded where manifests/receipts make them identifiable. Review the frozen manifest before execution; do not resample after seeing outputs.

## One selected experiment

- A: unchanged dense Kohaku evidence.
- Treatment: Bounded dense-preserving lexical union + authenticated source-span/table completion.
- Same frozen planner query per question, index, dense retrieval and reranking, native prompt text outside the evidence region, model `deepseek/deepseek-v4.1-flash-1017`, Wafer route, output/schema/serialization, and scorer.
- Retrieval and planning run once per question; exact same question's A/treatment generation receives its variant context. No Scientific Proof.
- One answer per arm, no quality retries, no automatic fallbacks. Freeze both prediction files before reading labels; score answer accuracy, Citation F1, Official Score, false abstentions and regressions of previously correct answers.
- Treatment retains dense order and all dense-visible nodes; it uses a 20,000-byte / 16-span lexical supplement plus at most 8 completion spans. It does not use q153-specific logic.

This is a proposed test only. Offline evidence gains did not measure answer accuracy, citation quality or answer-level source support.

## Request and cost forecast

Maximum planned physical requests: **72** (24 shared planning/retrieval + 48 native answers); retries disabled. Request envelopes remain at most 50,000 UTF-8 bytes / 512 output tokens for planning and 200,000 bytes / 4,096 output tokens for each native answer. Treating UTF-8 request bytes as a conservative token ceiling, and using the larger of the locked Stage 8C rates ($0.05 input/$0.60 output per million) and the public Wafer rate listing ($0.07 input/$0.50 output per million), the worst-case sum is:

- Input: (24 × 50,000 + 48 × 200,000) × $0.07 / 1,000,000 = **$0.756000**.
- Output: (24 × 512 + 48 × 4,096) × $0.60 / 1,000,000 = **$0.125338**.
- Raw upper estimate: **$0.881338**; with 20% uncertainty margin: **$1.057606**.
- Suggested future hard allocation, if separately approved: **$1.10**; this is not authorized.

OpenRouter's current model/provider listing shows Wafer offers including $0.07/$0.50 and another $0.036/$0.50 per million input/output tokens; its weighted effective Wafer price is lower and reflects cache/discount behavior. The estimate above uses the higher posted input rate and the old locked higher output rate. [OpenRouter model pricing](https://openrouter.ai/deepseek/deepseek-v4.1-flash-1017). DeepSeek's direct endpoint has a different peak/off-peak rate card; it must not be substituted for the Wafer route. [DeepSeek official pricing](https://api-docs.deepseek.com/quick_start/pricing/).

Public prices do not verify the account's route, effective price, balance or shared liabilities. Before dispatch, refresh provider availability/pricing, account credit, shared journal holds, token ceilings, single-writer ownership and run-specific authorization, then recompute an atomic RunBudget cap. If any cannot be confirmed, do not dispatch.

## Commands and readiness boundary

Offline replay (executed successfully, no provider calls):

```powershell
Set-Location E:\GPU154_Export\WattBot2026
.step5-local-env\Scripts\python.exe repro\stage8d\run_evidence_quality.py
```

The Stage 8C paid runner/command is locked to a different 12-question, three-arm experiment and cannot execute this 24-question A/treatment protocol. Therefore there is **not yet a valid paid execution command**. A small isolated RunBudget-backed two-arm runner and run-specific authorization must be prepared after separate approval. No existing Stage 8C authorization or command authorizes this experiment.
