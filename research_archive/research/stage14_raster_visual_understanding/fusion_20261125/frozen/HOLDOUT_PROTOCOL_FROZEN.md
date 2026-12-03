# Holdout protocol frozen before Qwen inference

- Compare D (direct Qwen image QA) with A1 (question-conditioned image-only structured perception).
- Use the frozen FP16, non-thinking prompts and 1,200-token limit. Do not supply Paddle tables.
- Keep the existing frozen question set, scoring rules, and image hashes unchanged.
- Primary endpoint: paired positive-question accuracy under the frozen exact tolerances/ranges/categories/booleans. Report controls, parse failures, and latency separately.
- Select A1 as the evidence-perception candidate because it ties D on development accuracy (20/24) while returning structured evidence needed by the native reasoning backbone. D is the strongest standalone answer baseline on development (20/24) and is the holdout comparator; its median latency is 1.74 s versus 18.49 s for A1.
- Do not retune prompts, architecture, or thresholds after viewing any holdout Qwen outputs.

## Independence caveat

The pre-existing `experiments/paddle_fp32_holdout.jsonl` was created before the prompts and questions were frozen (file timestamps 20:57 and 20:58/21:20 on 2026-11-25). Its contents have not been inspected during this continuation, and Paddle tables are excluded from the frozen comparison. However, the timestamp ordering means the stronger claim that no holdout model output could have informed earlier prompt or architecture work cannot be verified from the available audit trail. Any Qwen result on these figures will therefore be described as unseen-figure validation with a blinding caveat, not fully independent validation.
