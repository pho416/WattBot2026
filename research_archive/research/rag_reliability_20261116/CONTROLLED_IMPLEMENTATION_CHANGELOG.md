# Controlled implementation changelog

## Starting state and safety boundary

- Host `gpu154-4029GPTRT2`; project `pwd -P` and `realpath` both resolved to `/mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026`.
- The requested existing interpreter was accessible with the approved elevated execution: Python 3.11.16, pytest 8.4.2. The project `.venv` launcher is a symlink to that same interpreter; no environment was created or altered.
- Before changes, Git was already dirty: 31 tracked files modified/deleted and many untracked files. `wattbot/evidence_ordering.py` and `tests/test_evidence_ordering.py` were pre-existing untracked additions. They were inspected before integration; no pre-existing changes were reset.
- Test-side-effect audit found mock/synthetic transport boundaries; no live inference was run by tests. The current complete suite cannot collect because required modules are missing; no dependencies were installed.
- Frozen PDFs, indexes, protected labels, historical submissions/checkpoints, ledgers, current model/provider/decoding, request/page limits, and proof verification were not edited.

## Change 1 — opt-in proof-context ordering

**Before:** `wattbot/evidence_ordering.py` exposed stable document-group ordering and prompt construction, but no canonical caller referenced it. The saved q243 second request contained 54 packets from 13 documents; Dodge page 7 was packet 49. The saved serialized prompt also had a false `"In"` entity in `question_evidence_requirements`.

**Implementation:**

- Added `ordered_prompt` in [evidence_ordering.py](../../../wattbot/evidence_ordering.py#L123). It passes the existing issue list to the original builder, applies the existing `build_prompt` ordering only when enabled, and writes an optional trace. The group score uses the best single packet, so it cannot create a cross-passage evidence join. Opener cleanup is limited to a matching first question token, and a preposition is removed only before a determiner/number; a sentence-initial chemical symbol in a different question is retained.
- Integrated the feature in [KohakuWattBot.__init__ and refine_native](../../../wattbot/kohaku_production.py#L101) immediately before the proof prompt reaches `scientific.refine`. Invalid non-Boolean policies and use without a source-bound proof stage fail closed. The source-bound evaluator and `reject_native_fallback` behavior remain unchanged.
- Recorded the flag in output metadata in [KohakuWattBot.answer](../../../wattbot/kohaku_production.py#L281).
- Added top-level `evidence_ordering: false` to baseline, control, and candidate profiles. [canonical_profile](../../../wattbot/submission_run.py#L391) validates a Boolean and disallows the flag for baseline; [canonical_prepare](../../../wattbot/submission_run.py#L463) freezes the value into each run policy. The [profile guide](../../../configs/inference/README.md#L7) states that all current profiles keep it OFF.

**After:** With the *same saved q243 candidate packet set*, offline assembly moves Dodge page 7 from packet 49 to packet 6, retains all 54 IDs and source text, removes only the false `In` entity, and changes serialized user-prompt length from 172,981 to 172,977 characters. No model call was made. A separate real paid q243 pilot had also succeeded with the same proof-system prompt, 66 packets/18 documents, and Dodge page 7 at position 61/66, so the ordering effect cannot be called a causal accuracy improvement or a demonstrated q243 fix.

**Regression tests:** `tests/test_evidence_ordering.py` now has ten cases including canonical integration, feature tracing, off-by-default behavior, prompt-size fallback, source/page identity, same-study ordering without joins, a single-source H100-style packet, an atomic q222-style table, and a strict insufficiency/abstention control. Broader source-bound negative controls were run in evidence-selection, source-selection, scientific, and operand-verification suites.

## Offline test record

All pytest commands below used `/mmlab_students/storageStudents/nguyenvd/anaconda3/envs/nova-jepa/bin/python` (Python 3.11.16, pytest 8.4.2). The exact pre-change full-suite attempt collected **423 tests** and failed collection in **10 modules**. Post-change collection finds **426 tests** and the same 10 dependency-blocked modules.

Commands and results:

```text
python -m pytest --collect-only -q                 # baseline: 423 collected, 10 collection errors
python -m pytest -q                                 # baseline: 10 collection errors; no tests executed
python -m pytest tests/test_evidence_ordering.py -q # pre-change: 7 passed; final module tests are included in the 58-pass group below
python -m pytest tests/test_evidence_ordering.py tests/test_scientific.py tests/test_evidence_selection.py tests/test_source_selection.py tests/test_operand_verification.py -q
                                                   # 58 passed
python -m pytest tests/test_canonical_inference.py::test_all_profiles_use_one_class_and_exact_paid_dependencies -q
                                                   # 1 passed
python -m pytest -q                                 # post-change: 10 collection errors; no full-suite PASS
python -m pytest --collect-only -q                  # post-change: 426 collected, 10 collection errors
```

The post-change full suite still fails at collection because `python-dotenv` (`dotenv`), `bm25s`, and `PyMuPDF` (`pymupdf`) are missing from the currently accessible interpreter. The affected test modules are `test_campaign_amendments`, `test_campaign_budget`, `test_indexing`, `test_openrouter_resume`, `test_paired_pilot_scope`, `test_parsing`, `test_pdf_tables`, `test_q145_recovery`, `test_table_geometry`, and `test_table_structure_gate`. No claim is made that the complete suite passed. No packages were installed, and no test body ran in either full-suite attempt.

## Remaining risks

- Context ordering is lexical. It can put a wrong-study number first; it cannot prove the benchmark/model relation. Every packet and strict verifier remains in place, but model behavior after reordering is unmeasured.
- The false opener cleanup applies to the JSON entity list only. Domain strings that legitimately use an opener-like token need a regression fixture before broader use.
- The run profiles remain OFF; this feature was not activated for inference. Current saved q222/q133 correct results remain historical smoke evidence and were not regenerated. No fresh model accuracy improvement is established.
