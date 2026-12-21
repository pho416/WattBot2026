"""Unified Experimental WattBot Pipeline Integration (Stage 16).

Cleanly wires the validated experimental components without modifying canonical ``candidate``
configuration or historical runners:
  1. Offline Jina + KVault + ExtractionCache restoration (``wattbot.retrieval.packing.builder_restore``).
  2. Lexical Fusion F: BM25 + BM25L (delta=0.5) per-query RRF (``wattbot.retrieval.lexical_e2e``).
  3. Fusion-Preserving Packer V2 (``wattbot.retrieval.packing.packer``).
  4. Stage 10A C2 + Stage 12 Scoped Vector Figure Ties (``V``).
  5. Safe Same-Document Dense Deduplication (``safe_dedupe_serialized_body``).
  6. Optional / Conditional Stage 14 RAFR-v1 + GAVE V6 visual enrichment (opt-in flag
     ``enable_rafr_visual=False`` by default to keep visual enrichment isolated during
     text/table/vector evaluations).
  7. Frozen M1 Native Reasoning Model (``deepseek/deepseek-v4.1-flash-1017``,
     ``reasoning={"effort": "medium"}``, ``max_tokens=8192``, ``temperature=0.0``,
     ``deterministic_v2=True``).
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[3]


@dataclass(frozen=True)
class UnifiedPipelineConfig:
    model_id: str = "deepseek/deepseek-v4.1-flash-1017"
    reasoning_enabled: bool = True
    reasoning_effort: str = "medium"
    max_tokens: int = 8192
    temperature: float = 0.0
    deterministic_v2: bool = True
    use_lexical_fusion: bool = True
    use_packer_v2: bool = True
    use_safe_dense_dedup: bool = True
    use_vector_figure_ties: bool = True
    enable_rafr_visual: bool = False
    supplemental_byte_budget: int = 20_000
    max_supplemental_spans: int = 16

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def prepare_unified_request(
    base_bd_c2_body: dict[str, Any],
    *,
    question: str,
    answer_unit: str,
    config: UnifiedPipelineConfig = UnifiedPipelineConfig(),
    rafr_enrichment_fn=None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Apply safe dense deduplication, optional conditional RAFR visual enrichment, and M1 pinning.

    Offline and side-effect-free (no API calls). Preserves provenance and returns a structured
    assembly receipt alongside the final native OpenRouter request body.
    """
    from wattbot.generation.native_answer import build_arm_request_body
    from wattbot.retrieval.packing.packer import safe_dedupe_serialized_body
    from wattbot.common import digest

    receipt: dict[str, Any] = {
        "config": config.to_dict(),
        "input_body_sha256": digest(base_bd_c2_body),
        "dense_dedup": {"enabled": config.use_safe_dense_dedup, "removed_exact_dups": 0, "removed_bytes": 0},
        "rafr_visual": {"enabled": config.enable_rafr_visual, "status": "disabled"},
    }
    cur_body = base_bd_c2_body
    if config.use_safe_dense_dedup:
        cur_body, dmeta = safe_dedupe_serialized_body(cur_body)
        receipt["dense_dedup"] = {"enabled": True, **dmeta}

    if config.enable_rafr_visual and rafr_enrichment_fn is not None:
        cur_body, rmeta = rafr_enrichment_fn(cur_body, question=question, answer_unit=answer_unit)
        receipt["rafr_visual"] = {"enabled": True, **rmeta}

    final_req = build_arm_request_body(
        cur_body,
        model_id=config.model_id,
        reasoning_enabled=config.reasoning_enabled,
        reasoning_effort=config.reasoning_effort,
        max_tokens=config.max_tokens,
        temperature=config.temperature,
    )
    receipt["final_request_sha256"] = digest(final_req)
    return final_req, receipt
