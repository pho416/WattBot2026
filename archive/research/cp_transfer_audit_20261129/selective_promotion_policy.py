"""WP4 — opt-in, default-off, minimum-perturbation selective-promotion policy.

Research artifact only (outputs/research), NOT wired into repro/ or any live
request path. Operates purely offline on an already-built wire body plus a
dict of cached whole-block Qwen3-VL-Reranker-2B "generic" scores.

Design constraints honored:
  - enabled=False by default; disabled call returns the body byte-identical.
  - Moves only whole [ref_id=...] blocks (the only producer-authenticated
    atomic unit found at this boundary; see WP3 note below) -- never splits
    or reconstructs sub-block structure from wire text as a movable unit.
  - Only blocks inside the 'main' placement region (before the first
    'JSON Answer:' cue) are eligible; the post-cue / supplemental region is
    left untouched, consistent with the existing relocate_post_cue_evidence
    boundary in repro/post_oracle/prompt_placement.py.
  - A block is only ever moved if it has a cached score; blocks with no
    score keep their original relative position (no guess-based movement).
  - Eligibility threshold (score > PROMOTE_THRESHOLD) is frozen and generic
    (score sign from the model's own yes/no log-odds, i.e. log P(yes)>log
    P(no)); it was fixed before any dry run and is NOT fit to reproduce
    q029's historical successful permutation.
  - Promotion is a stable partition, not a full sort: eligible-scored blocks
    move as a group to the very front of the main evidence region (position 0
    of `spans`, i.e. the first block after `head`); their relative order among
    themselves, and the relative order of every non-promoted block
    (scored-ineligible or unscored), is preserved exactly. Note this means
    non-promoted blocks shift to fill the vacated slots -- their RELATIVE
    order is fixed, not their absolute position (see WP1 verification below
    for the measured effect: max 5 ordinal positions on the q029 dry run).
  - Deterministic, QID-independent: no question id or gold label enters the
    rule, only the per-block cached score dict the caller supplies.
"""
from __future__ import annotations
import re, copy, hashlib

BLOCK_RE = re.compile(r"(\[ref_id=[A-Za-z0-9_.-]+\][\s\S]*?(?:\[/ref_id=[A-Za-z0-9_.-]+\]|(?=\n+\[ref_id=|\Z)))")
PROMOTE_THRESHOLD = 0.0  # frozen before any dry run: positive yes-vs-no log-odds


def split_main_blocks(body: str):
    """Split the Context: region into ordinal-indexed spans plus a residual
    tail, such that head + ''.join(spans in ANY permutation) + residual + tail
    is always byte-exact for the original multiset of spans in original order,
    and length-preserving for any permutation.

    BLOCK_RE only matches each block's own content; it does not match the
    inter-block separators (observed empirically: a single '\\n' before every
    block, found by diffing a naive join against the source wire -- an early
    version of this function silently dropped 103 separator bytes on q029
    before this was caught). To keep every byte accounted for while still
    letting blocks be reordered as atomic units, each span here is defined as
    [this match's start, next match's start) (or end-of-region for the last
    match), i.e. a block's own text PLUS the separator that immediately
    follows it travels with it as one atomic, hash-stable unit. Any leading
    gap before the first match is folded into `head` (never moved); the tail
    bytes after the main region start at the first `cue` occurrence."""
    ctx = body.index('\n\nContext:') + len('\n\nContext:')
    cue = body.rindex('JSON Answer:')
    head, main_region, tail = body[:ctx], body[ctx:cue], body[cue:]
    matches = list(BLOCK_RE.finditer(main_region))
    if matches and matches[0].start() > 0:
        head = head + main_region[:matches[0].start()]
    bounds = [m.start() for m in matches] + [len(main_region)]
    spans = [main_region[bounds[i]:bounds[i + 1]] for i in range(len(matches))]
    residual = ''  # fully absorbed into the last span's trailing bytes above
    return head, spans, residual, tail


def apply_selective_promotion(body: str, block_scores: dict[int, float], enabled: bool = False):
    """block_scores: {ordinal(0-based over split_main_blocks output): score}.
    Only ordinals present in block_scores are eligible for movement."""
    head, spans, residual, tail = split_main_blocks(body)
    before_hashes = [hashlib.sha256(s.encode()).hexdigest() for s in spans]
    reconstructed_original = head + ''.join(spans) + residual + tail
    if not enabled:
        return reconstructed_original, {
            'moved': [], 'ordinals_before': list(range(len(spans))), 'ordinals_after': list(range(len(spans))),
            'disabled': True, 'byte_exact_reconstruction': reconstructed_original == body,
        }

    scored_eligible = [i for i in range(len(spans)) if i in block_scores and block_scores[i] > PROMOTE_THRESHOLD]
    rest = [i for i in range(len(spans)) if i not in scored_eligible]
    new_order = scored_eligible + rest  # stable: preserves relative order within each partition
    new_spans = [spans[i] for i in new_order]
    new_body = head + ''.join(new_spans) + residual + tail
    after_hashes = [hashlib.sha256(s.encode()).hexdigest() for s in new_spans]
    return new_body, {
        'moved': scored_eligible,
        'ordinals_before': list(range(len(spans))),
        'ordinals_after': new_order,
        'disabled': False,
        'hashes_before': before_hashes,
        'hashes_after': after_hashes,
        # NOTE: this compares SORTED LISTS (multisets), not set(...), so it is
        # already occurrence-count-safe for duplicate block text -- verified
        # with a synthetic duplicate-block fixture in WP1 of the full-context
        # validation report. Renamed from an earlier 'hash_set_preserved' key
        # that implied (incorrectly) a true-set comparison; the comparison
        # itself was never changed.
        'content_multiset_preserved': sorted(before_hashes) == sorted(after_hashes),
        'relative_order_preserved_nonpromoted': rest == sorted(rest),
        'length_preserved': len(new_body) == len(reconstructed_original),
    }
