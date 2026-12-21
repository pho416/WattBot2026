# Final decision

**READY for a separately authorized controlled native A/B; not executed here.** The root causes are verified at the raw response and serializer boundary, the opt-in challenger is frozen, focused tests pass and canonical A's default configuration remains unchanged.

The prompt clarification targets the demonstrated `answer_unit="is_blank"` confusion without forcing answers or repairing outputs from explanation text. Boolean formatting extends the existing exact serializer only for the challenger and only when the question explicitly contains the Boolean marker. The archived replay confirms deterministic formatting behavior but cannot predict whether the model will answer more often or more correctly.

The next experiment should compare canonical A against `answer_contract_candidate` on a fresh, pre-frozen cohort with answerable unitless controls, explicit Boolean questions (including Boolean markers after a preamble), numeric/unit controls and genuine abstention controls. Use identical retrieval and evidence, freeze outputs before labels, and report accuracy, false abstentions, unsupported nonblank answers, citations and regressions. No production promotion is implied.
