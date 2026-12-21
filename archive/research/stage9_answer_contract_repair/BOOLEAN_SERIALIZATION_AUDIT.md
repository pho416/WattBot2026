# Boolean serialization audit

The unchanged scorer has no word-form Boolean coercion. The repository already has `serialize_explicit_boolean_answer`, which maps exact `True`/`False` strings to `1`/`0` only for explicitly Boolean questions, leaves canonical digits and abstentions unchanged, and does not touch citations or explanation.

Its historical classifier anchored `True or False` to the beginning of the question. That missed q469, whose question contains an explicit `True or False:` marker after a preamble. The helper now has a versioned opt-in argument for recognizing that same explicit marker anywhere in the question. Default callers retain the original anchored behavior, so canonical A and other profiles do not silently change. `answer_contract_candidate` opts into the extended classification and runs it after the existing answer serializer.

Offline archive replay converted q469 `False` → `0` and q393 `True` → `1`. It left all eight archived `is_blank` outputs unchanged. Already canonical `1`/`0`, non-Boolean categorical strings, ambiguous Boolean phrases and abstention values have focused regression tests. The conversion is serialization only: q469's substantive verdict remains the same and no scientific correctness claim follows from formatting it as `0`.
