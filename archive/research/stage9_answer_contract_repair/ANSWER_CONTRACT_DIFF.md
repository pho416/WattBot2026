# Answer contract diff

Canonical A uses the pinned Kohaku system prompt and user template unchanged. The answer contract challenger appends one opt-in system suffix:

> Answer-field contract: answer_unit specifies a measurement unit only. If it is "is_blank", no unit applies: do not treat this as abstention or explain/convert a unit. Give a supported unitless answer in answer_value. Use answer_value="is_blank" only when the substantive answer is unsupported by the provided context.

This clarifies the distinction without extracting an answer from `answer` or `explanation`, forcing a nonblank response, changing the schema, or introducing an answer checker. Numerical answers still follow the declared unit and precision. True abstentions remain `is_blank`.

The challenger uses the same baseline dense retrieval feature settings, planner, model, provider, temperature, output limits, answer schema, evidence serialization, source IDs and citations. The only intended runtime differences are the appended suffix and profile-pinned lossless Boolean formatting. The user template itself is unchanged.

Reproduction: `E:\GPU154_Export\WattBot2026\.step5-local-env\Scripts\python.exe -m pytest -q tests/test_stage9_answer_contract.py tests/test_canonical_inference.py`.
