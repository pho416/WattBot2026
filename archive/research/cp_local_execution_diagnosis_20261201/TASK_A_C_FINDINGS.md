# q015 recovery findings, reproduction, visual-env status (2026-12-01)
Paid calls: 0. No code or production defaults changed.

## Reproduction (host, outside sandbox; ~35 s). Inferred from the saved scripts/results, not re-run this session
cd WattBot2026 && conda_envs/wattbot2026/bin/python outputs/research/cp_local_execution_diagnosis_20261201/trace_q015_b5.py
(reads /tmp/cp_q015_fixture.json: 1 row, q015, saved P0 queries; config: depth-192 fusion, R1-C, Packer V2,
protected expansion 4000 B, RAFR/V1 disabled; dry_run, cp_offline). Result: RUN_RESULT_B5.json processed_new=1.
Pre-recovery request sha e90f95f0...56686b7 equals historical. /tmp is volatile: the fixture must be regenerated from the saved planner queries if gone.

## The two extra R-v2 recovery nodes (fresh selector, 82 visible IDs)
- agl2025:sec13:p27:s267 (sentence, 233 B): defines "consumptive use" in the Great Lakes Basin. Trigger T_off_passage_child_descent.
- glc2025:sec66:p242 (paragraph, 940 B): Wisconsin section of the GLC 2025 report. Trigger T_off_passage_section.
- Both are new to the visible set. 1624 of 4500 recovery bytes used, 0 rejected, original_evidence_preserved=true, so nothing protected was displaced.
- The historical run fed an empty visible-ID list, so its two candidates (agl2025:sec4:p9:s41, glc2025:sec57:p207) were rejected as
  "already_visible_verbatim". With a real list those same two are still correctly recognised as visible, and the selector picks other candidates.
  This is consistent with the intended contract; I have not independently audited the candidate ranking. Quality impact is unevaluated.

## Visual environment: NOT recovered
- Required (repro/stage14/models.json; repro/cp_runtime/STATUS.md): Qwen/Qwen3.5-9B @ c202236235762e1c871ad0ccb60c8ee5ba337b9a (~19.3 GB),
  Qwen A1-E0 reader, Qwen3-VL-Reranker-2B; venv-vlm (historically /tmp/wattbot-stage14.*/venv-vlm, now gone).
- Searched: ~/.cache/huggingface/hub (only bge-small, MiniLM, jina), data/phase2/models/hub (jina), a depth-7 find over /mmlab_students,/home,/data,/opt,/scratch
  for Qwen3.5*/venv-vlm (no hits). Search was name-based and bounded, not exhaustive.
- Required user action: point me to an archived copy of the weights/venv, or authorize a pinned-revision download (needs storage-quota and provenance sign-off).
