"""Unified Opt-In PRV Integration over Frozen B5+RAFR (A0).

Combines ONLY the three independently screened & passed components:
  - P: WP2 Guarded Planner Repair (preserves valid P0; deterministic clause fallback on cache miss)
  - R: WP3 Selective Evidence Recovery (post-Packer-V2, non-evicting, <= 4,500 B separate cap)
  - V: WP6 Neutralized V1-Prompt Comparative Visual Extraction (Qwen3.5-9B under /tmp; V1-Layer2 OFF)

Strictly keeps S (WP4) and B (WP5) OFF / HOLD. Never modifies frozen B5+RAFR defaults.
"""
from __future__ import annotations

import copy
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Mapping, Sequence

from wattbot.evidence.post_packer.guarded_planner import apply_guarded_planner_repair
from wattbot.evidence.post_packer.selective_recovery import run_selective_evidence_recovery
from wattbot.common import digest

_REF_RX = re.compile(r"\[ref_id=([A-Za-z0-9_.-]+)\]")
MAX_WIRE_BYTES = 256_000


@dataclass(frozen=True)
class PRVConfig:
    enable_p_guarded_planner: bool = True
    enable_r_selective_recovery: bool = True
    enable_v_comparative_visual: bool = True
    # Explicitly kept OFF / HOLD
    enable_s_prioritization: bool = False
    enable_b_operand_org: bool = False
    r_recovery_byte_budget: int = 4_500
    r_max_recovered_spans: int = 3
    max_wire_bytes: int = MAX_WIRE_BYTES


def resolve_prv_planner_queries(
    *,
    qid: str,
    question: str,
    answer_unit: str,
    p0_queries: Sequence[str],
    p1_cache_by_q: Mapping[str, Sequence[str]] | None = None,
    cfg: PRVConfig = PRVConfig(),
) -> tuple[list[str], dict[str, Any]]:
    """Stage 1 (P): Guarded planner repair with explicit cache-miss fallback handling."""
    if not cfg.enable_p_guarded_planner:
        return list(p0_queries), {"enabled": False, "repair_triggered": False, "cache_miss": False, "final_queries": list(p0_queries)}

    cached_p1 = (p1_cache_by_q or {}).get(qid)
    cache_miss = cached_p1 is None
    final_qs, rcpt = apply_guarded_planner_repair(
        qid=qid,
        question=question,
        answer_unit=answer_unit,
        p0_queries=p0_queries,
        candidate_repaired_queries=cached_p1,
    )
    rcpt["enabled"] = True
    rcpt["p1_cache_miss"] = cache_miss
    return final_qs, rcpt


def apply_prv_post_retrieval(
    base_request: Mapping[str, Any],
    *,
    qid: str,
    question: str,
    answer_unit: str,
    visible_node_ids: Sequence[str],
    fts_db_path: Path,
    v1_visual_record: Mapping[str, Any] | None = None,
    cfg: PRVConfig = PRVConfig(),
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Stage 2/3 (R + V): Apply non-evicting selective recovery (R) and V1 visual (V) over B5+RAFR body.

    Enforces:
    - 100% original B5+RAFR message & visible ref preservation (strictly append-only).
    - Separate bounded recovery budget for R (<= 4,500 B).
    - Total serialized wire bytes <= cfg.max_wire_bytes (256 KB fail-closed guard).
    """
    assert not cfg.enable_s_prioritization and not cfg.enable_b_operand_org, "S and B must remain on HOLD"

    cur = copy.deepcopy(dict(base_request))
    orig_msg = cur["messages"][1]["content"]
    orig_sha = digest(cur)
    orig_vis_docs = list(dict.fromkeys(_REF_RX.findall(orig_msg)))
    cur_bytes = len(json.dumps(cur, ensure_ascii=False).encode("utf-8"))

    r_rcpt: dict[str, Any] = {"enabled": cfg.enable_r_selective_recovery, "applied": False, "selected_node_ids": []}
    v_rcpt: dict[str, Any] = {"enabled": cfg.enable_v_comparative_visual, "applied": False}

    additions: list[str] = []

    # 1) R — Selective Evidence Recovery (bounded separate budget, non-evicting)
    if cfg.enable_r_selective_recovery:
        r_sel, rcpt = run_selective_evidence_recovery(
            question=question,
            answer_unit=answer_unit,
            visible_doc_ids=orig_vis_docs,
            visible_node_ids=visible_node_ids,
            visible_text=orig_msg,
            fts_db_path=fts_db_path,
            recovery_byte_budget=cfg.r_recovery_byte_budget,
            max_recovered_spans=cfg.r_max_recovered_spans,
        )
        r_rcpt = {"enabled": True, "applied": False, **rcpt}
        if r_sel:
            r_blocks = [
                f"[ref_id={s['document_id']}]\n(Selective recovery [{s['trigger']}]: {s['node_id']}, p.{s['page']})\n{s['text']}\n[/ref_id={s['document_id']}]"
                for s in r_sel
            ]
            r_text = "\n\n".join(r_blocks)
            if cur_bytes + len(r_text.encode("utf-8")) + 16 <= cfg.max_wire_bytes:
                additions.append(r_text)
                cur_bytes += len(r_text.encode("utf-8")) + 16
                r_rcpt["applied"] = True
            else:
                r_rcpt["skipped_reason"] = "total_256kb_wire_limit"

    # 2) V — Neutralized V1-Prompt Comparative Visual Extraction (append-only, never evicts A1-E0 or text)
    if cfg.enable_v_comparative_visual and v1_visual_record and v1_visual_record.get("v1_evidence"):
        fid = str(v1_visual_record["figure_id"])
        doc = fid.split("::")[0]
        v_text = (
            f"[ref_id={doc}]\n"
            f"V1 Comparative Visual Extraction ({fid}):\n"
            + json.dumps(v1_visual_record["v1_evidence"], ensure_ascii=False)
            + f"\n[/ref_id={doc}]"
        )
        if cur_bytes + len(v_text.encode("utf-8")) + 16 <= cfg.max_wire_bytes:
            additions.append(v_text)
            cur_bytes += len(v_text.encode("utf-8")) + 16
            v_rcpt = {
                "enabled": True,
                "applied": True,
                "figure_id": fid,
                "obs_count": len(v1_visual_record["v1_evidence"].get("observations") or []),
                "added_bytes": len(v_text.encode("utf-8")),
            }
        else:
            v_rcpt = {"enabled": True, "applied": False, "skipped_reason": "total_256kb_wire_limit"}

    if additions:
        cur["messages"][1]["content"] = orig_msg + "\n\n" + "\n\n".join(additions)

    final_msg = cur["messages"][1]["content"]
    final_vis_docs = list(dict.fromkeys(_REF_RX.findall(final_msg)))
    final_sha = digest(cur)
    final_wire_bytes = len(json.dumps(cur, ensure_ascii=False).encode("utf-8"))

    assert orig_msg in final_msg, "PRV violated non-eviction invariant!"
    assert all(d in final_vis_docs for d in orig_vis_docs), "PRV dropped original visible ref!"
    assert final_wire_bytes <= cfg.max_wire_bytes or final_sha == orig_sha, "PRV exceeded 256 KB wire limit!"

    return cur, {
        "question_id": qid,
        "changed_vs_base": final_sha != orig_sha,
        "original_evidence_preserved": True,
        "final_request_sha256": final_sha,
        "final_wire_bytes": final_wire_bytes,
        "R": r_rcpt,
        "V": v_rcpt,
    }
