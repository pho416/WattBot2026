# WattBot storage migration receipt — 2026-11-26

The quota service returned connection refused; filesystem free space is not account quota. No quota bypass and no paid call was used.

## Removed

All paths were owned by this user. The following obsolete scratch assets were removed after checking the active process list and preserving research results and model identifiers:

- `/tmp/wattbot-stage14.VJejE4/models/R2` (ChartVerse, 17,550,302,240 bytes).
- `/tmp/wattbot-stage14.VJejE4/models/R3` (PP-Chart2Table, 1,434,691,877 bytes).
- `/tmp/wattbot-stage14.VJejE4/pip-cache` (6,325,529,677 bytes).
- `/tmp/wattbot-chartdete-pip` (2,108,801,976 bytes).
- `/tmp/wattbot-chartdete-weights/cascade_rcnn_swin-t_fpn_LGF_VCE_PCE_coco_focalsmoothloss` (3,091,243,093 bytes), after byte comparison and successful element and bar inference from persistent copies.
- `/tmp/wattbot-stage14.VJejE4/paddlex-cache/official_models/PP-OCRv5_server_det` and `en_PP-OCRv5_mobile_rec` (the former scratch cache total was 96,438,411 bytes), after byte comparison and successful OCR inference from persistent copies.
- `wattbot_external/stage14-pip-cache` (38,349,732 bytes; disposable package download cache).
- `WattBot2026/WattBot2026_GPU154_Update.zip` (2,060,256,613 bytes). All 11,056 extracted files matched archive entry sizes and CRCs; `WattBot2026/WattBot2026_GPU154_Update/` remains.

The removed scratch directory measurements total approximately 28.5 GiB including the pre-migration Paddle cache total. Persistent gross deletion was 2,098,606,345 bytes; approximately 96,407,315 bytes of Paddle model cache were added. Directory totals include metadata and may not equal blocks freed when hardlinks exist. The inspected CACHED files were independent regular files, not symlinks or hardlinks.

## Persisted model assets

- `wattbot_external/stage14_gave/cascade_rcnn_swin-t_fpn_LGF_VCE_PCE_coco_focalsmoothloss/` (3,091,218,157 bytes); element SHA-256 `aef812b0e37faf7ce1f27e1874c37bf7a429ba7716c962bb022ce8f48851f772`, bar `e3331e82e94c8934a9b34c5aada07366938a4434f3f19565b378eb6d2dfb4a03`. Both ran successfully using their persistent weights.
- `wattbot_external/stage14_gave/paddlex-cache/` (96,407,315 bytes). PP-OCRv5 server detection and English mobile recognition ran successfully with this cache.
- Qwen3.5-9B revision `c202236235762e1c871ad0ccb60c8ee5ba337b9a` remains at `/tmp/wattbot-stage14.VJejE4/models/R1/` (19,329,322,640 bytes). Previous persistent copy failed after approximately 5.5 GiB, and the incomplete copy was removed. About 2 GiB of persistent files were subsequently freed, so the observed shortfall is roughly 11 GiB or more, subject to unknown quota and concurrent use. A full verified destination copy is required before its scratch original can be removed.

At the user's direction, working environments were not migrated: Qwen `/tmp/wattbot-stage14.VJejE4/venv-vlm` (6,110,557,636 bytes), Paddle `/tmp/wattbot-stage14.VJejE4/venv-paddle` (6,470,417,306 bytes), CACHED `/tmp/wattbot-chartdete-env` (4,432,926,996 bytes), and project WattBot `.venv`. Legacy Paddle remains in scratch pending environment consolidation.

## Configuration and safeguards

`wattbot_external/runtime/wattbot-storage.sh` sets WattBot-scoped cache, model-download, Conda and temporary directories under the assigned workspace. Experimental GAVE adapters also set defaults via `repro/stage14_gave/storage.py`; existing explicit overrides still take precedence. This does not automatically change unrelated tools or global account settings.

`RESEARCH_INVENTORY.md` maps the principal stage decisions and reproducibility artifacts. Research directory measured about 5.0 GiB before cleanup and remains about 5.0 GiB; no research files were deleted or compressed. Five 458,162,176-byte historical native DB files share SHA-256 `3ce039bb8c166f3aa5c306135197d10b2b5dd277b651976801b20ff3e54edc14`, but were not linked or removed because shared writable SQLite semantics and historical runner dependencies were not fully resolved. Frozen duplicate PNGs also remain. Budget ledgers and historical requests/responses remain intact.

Focused tests: `tests/test_stage14_gave.py`, `tests/test_stage14_raster.py`, `tests/test_api_budget.py`, and `tests/test_credential_security.py`: 103 passed. Native index read-only `PRAGMA quick_check`: ok. Native20 budget ledger SHA-256 after cleanup: `b9bee60f8dc8ae46a7f9fe6357c4dfdaf55fc5deffe907656aa3c43387463f64` (no pre-cleanup comparison was captured). A source-authenticated q565 request composition plumbing example was preserved in `stage14_raster_visual_understanding/structural_first_20261126/native_request_plumbing_q565.json`; its automatic selection and caption-only evidence do not validate the visual pipeline.

The authenticated local Jina embedding model subsequently loaded successfully in the WattBot environment and reported dimension 1024. This check did not execute a paid call. The tokenizer emitted a pre-existing regex warning. Qwen was not reloaded from persistent storage because its destination copy could not be completed; the latest successful Qwen inference used its scratch checkpoint.
