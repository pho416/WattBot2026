# Implementation audit

## Finding

The `answer_unit="is_blank"` failures originate in the native model response, not parser rewriting. The pinned Kohaku system prompt says `answer_unit` indicates the unit and requires reasoning about and expressing the answer in that unit. The user template repeats the instruction to interpret and explain the unit. Neither active template clarifies that the sentinel means “no unit applies.” The same prompts separately use `is_blank` as the abstention value. The archived raw JSON already contains `answer_value: "is_blank"`; `kohaku_live._serialize_native_result` preserves that sentinel and does not mine `answer` or `explanation` to fill it.

For q446, q440, q506-D, q289-E/G, q460-E/G and q355-A, the archived raw and parsed values are blank while the explanation states a substantive answer or Boolean conclusion. This is model-produced field inconsistency. q355 stays a genuine serialized abstention in replay even though its explanation suggests False; the challenger does not extract that claim.

Boolean normalization already exists in `answer_serialization.py` and in the pinned upstream parser. The exposed failure is narrower: the canonical helper only classifies a question when it begins with `True or False`. q469 has an introductory sentence before that explicit marker, so archived `False` reaches its prediction unchanged. q393 begins with the marker and archived `True` can be serialized as `1`.

## Runtime path

`KohakuWattBot.answer` selects a prompt contract by opt-in profile, then calls `kohaku_live.answer`. The baseline route calls Kohaku `run_qa` with the original system/user templates and `additional_info={"answer_unit": question.answer_unit}`. Kohaku parses its JSON; `_serialize_native_result` validates required keys and citation membership, maps only blank sentinels to abstention, and emits the submission record. The production answer serializer runs after native generation. Stage 9 adds a profile-only prompt suffix and invokes the existing explicit Boolean serializer in embedded-marker mode. It does not rewrite answer text from the explanation.

## Scorer contract

Unchanged `Score.py` treats blank as abstention, scores answer values and citation F1, and gives `answer_unit` zero score weight. Its numeric path expects numeric values such as `1`/`0`; it does not convert words `True`/`False` into numbers. The scorer file hash is recorded in `FROZEN_CHALLENGER.json`.

## Exposed case trace

The exact raw response, parser output, submission, prompt and evidence are preserved in the historical prediction files. `ARCHIVED_RESPONSE_REPLAY.json` records raw/parsed/submission values, response and artifact hashes, citations and explanations for the named cases. It changes no historical artifact. Prompt-level and serializer tests use mocks only; there were no provider calls.
