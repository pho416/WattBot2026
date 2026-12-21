# Unused wattbot modules

Moved out of `wattbot/` on 2026-12-21. Nothing imported them: no CLI entry point, production runner, script or test
(checked with a static import graph over the repository). They are kept for reference and are not importable as
`wattbot.*` any more.

| Module | What it did |
|---|---|
| `audit.py` | corpus check independent of download manifests |
| `diagnostics.py` | readable report from measured artifacts |
| `phase2.py`, `phase2_resources.py`, `neural_retrieval.py` | Phase 2 development CLI, hardware measurement and dense retrieval; `neural_retrieval.py` already imported functions that no longer exist in `wattbot.fusion` |
| `paperqa_fidelity.py` | offline PaperQA source-boundary audit |
| `cp_answerability.py` | opt-in two-stage answerability verifier (abstain-only), not promoted |

`cp_primary_attribution.py` was listed here by mistake on 2026-12-21: the recovery passes load it by file path, which the
import graph did not see. It is back in the source tree as `src/wattbot/grounding/primary_attribution.py`.
