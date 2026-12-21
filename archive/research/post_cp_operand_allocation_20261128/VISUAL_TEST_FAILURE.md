# Existing visual test failure (separate from operand allocation)

The broad focused-suite run reports `tests/test_stage18d_certificate_visual.py::test_visual_v1_prompt_and_layer2_absence_vs_uncertainty` as failed: it asserts that the frozen `A1_E0_PROMPT_V1` contains the literal string `argmax`, but the current prompt does not. This same assertion was observed before these allocation changes. The visual prompt and frozen CP were not modified. This is not evidence about allocation accuracy and has not been waived or fixed here.

Command: `python -m pytest tests/test_stage18b_shadow_attribution.py tests/test_post_oracle_components.py tests/test_stage18b_planner_ecll.py tests/test_stage18c_retrieval_bundles.py tests/test_stage18d_certificate_visual.py -q` using the local wattbot2026 environment: **46 passed, 1 failed**.
