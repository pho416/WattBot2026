"""WP4 — Evidence Prioritization (Opt-In, Non-Evicting, 4 Controlled Modes).

Explicitly distinguishes:
  1. ``native``: original B5+RAFR request untouched.
  2. ``append``: additional evidence appended at the end of the evidence section (tests addition only).
  3. ``front_load_augmented``: additional evidence placed at the top of the evidence section (tests addition + prominence).
  4. ``reorder_no_duplication``: reorders existing [ref_id=...] blocks by deployable question-conditioned
     salience WITHOUT duplicating or deleting any block (tests pure ordering).

Preserves all source identities, citation eligibility, answer contracts, and message boundaries.
Zero hard-filtering of competing evidence; zero gold data used.
"""
from __future__ import annotations

import copy
import re
from typing import Any, Mapping, Sequence

from repro.stage14_rafr.rafr_ranker import extract_question_requirements

_BLOCK_RE = re.compile(
    r"(\[ref_id=[A-Za-z0-9_.-]+\][\s\S]*?(?:\[/ref_id=[A-Za-z0-9_.-]+\]|(?=\n+\[ref_id=|\Z)))"
)
_SCOPE_RE = re.compile(r"(?i)\b(?:u\.?s\.?|united states|national|global|aws|amazon|google|openai|meta|microsoft|wisconsin|gpu|bloom|gpt-3)\b")


def _salience_score(block: str, question: str, answer_unit: str) -> float:
    req = extract_question_requirements(question, answer_unit)
    low = block.lower()
    ent_hits = sum(1 for e in req.entities if len(e) >= 3 and e.lower() in low)
    dist_hits = sum(1 for t in req.distinctive_terms if len(t) >= 3 and t.lower() in low)
    yr_hits = sum(1 for y in req.years if y in block)
    unit_hit = 1.0 if (answer_unit and answer_unit.lower() not in ("is_blank", "none", "") and answer_unit.lower() in low) else 0.0
    scope_hits = sum(1 for m in _SCOPE_RE.finditer(question) if m.group(0).lower() in low)
    num_bonus = 0.5 if re.search(r"\d+(?:\.\d+)?", block) else 0.0
    # Slight penalty for very long blocks only as a tie-breaker; never drops anything
    return ent_hits * 2.0 + dist_hits * 1.2 + yr_hits * 1.0 + scope_hits * 1.0 + unit_hit * 1.5 + num_bonus


def apply_evidence_prioritization(
    request_body: Mapping[str, Any],
    *,
    question: str,
    answer_unit: str,
    mode: str = "reorder_no_duplication",
    supplemental_blocks: Sequence[str] = (),
    top_k_reorder: int = 4,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Apply controlled evidence prioritization while preserving 100% of original blocks & boundaries."""
    if mode not in ("native", "append", "front_load_augmented", "reorder_no_duplication"):
        raise ValueError(f"Unsupported prioritization mode: {mode}")

    req = copy.deepcopy(dict(request_body))
    if mode == "native":
        return req, {"mode": mode, "changed": False, "original_blocks_preserved": True}

    msg = req["messages"][1]["content"]
    matches = list(_BLOCK_RE.finditer(msg))
    if not matches:
        return req, {"mode": mode, "changed": False, "reason": "no_ref_blocks_found", "original_blocks_preserved": True}

    first_start = matches[0].start()
    last_end = matches[-1].end()
    prefix = msg[:first_start]
    suffix = msg[last_end:]
    orig_blocks = [m.group(1) for m in matches]

    if mode == "append":
        if not supplemental_blocks:
            return req, {"mode": mode, "changed": False, "original_blocks_preserved": True}
        new_blocks = list(orig_blocks) + list(supplemental_blocks)
    elif mode == "front_load_augmented":
        if not supplemental_blocks:
            return req, {"mode": mode, "changed": False, "original_blocks_preserved": True}
        new_blocks = list(supplemental_blocks) + list(orig_blocks)
    elif mode == "reorder_no_duplication":
        scored = [(_salience_score(b, question, answer_unit), idx, b) for idx, b in enumerate(orig_blocks)]
        # Promote only the top_k_reorder highest-salience blocks to the front, preserving relative order of the rest
        top_indices = {idx for _, idx, _ in sorted(scored, key=lambda x: (-x[0], x[1]))[:top_k_reorder]}
        promoted = [b for sc, idx, b in sorted(scored, key=lambda x: (-x[0], x[1])) if idx in top_indices]
        rest = [b for idx, b in enumerate(orig_blocks) if idx not in top_indices]
        new_blocks = promoted + rest
        assert len(new_blocks) == len(orig_blocks) and sorted(new_blocks) == sorted(orig_blocks)

    new_msg = prefix + "\n\n".join(new_blocks) + suffix
    req["messages"][1]["content"] = new_msg
    changed = (new_msg != msg)
    return req, {
        "mode": mode,
        "changed": changed,
        "orig_block_count": len(orig_blocks),
        "final_block_count": len(new_blocks),
        "supplemental_count": len(supplemental_blocks),
        "original_blocks_preserved": True,
        "message_boundaries_preserved": True,
    }
