"""selective_promotion_policy v2 (corrected; v1 file preserved unchanged for history).

Opt-in, default-off, fail-closed stable-partition promotion of whole evidence
blocks using cached Qwen3-VL-Reranker-2B generic yes/no logit margins.
Research artifact; not wired into frozen CP or any runner.

Frozen behaviour (unchanged from v1): units with a finite, bound score > 0
move, in original relative order, to the front of the MAIN context region;
all other units keep their relative order behind them. Relative order of
non-promoted units is preserved; absolute positions are not.

First-block semantics: no existing artifact predeclared first-block
preservation. The only such phrase was a stale v1 docstring line; the
predeclared/implemented behaviour is "promoted units to the front of the main
region". Not chosen using any gold outcome.

v2 contracts:
 * disabled -> original request object returned immediately, no parsing.
 * boundaries from the existing fail-closed segmented parser (_segments:
   exactly one Context:, one 'Return STRICT JSON' marker, one answer cue, ordered,
   nothing after the cue); no first/last literal cue search.
 * block = source tag .. end of own content; the newline run before the next
   tag/region end is a FIXED separator slot (never attached to a movable block).
   Region prefixes, the post-instruction region, instructions, cue stay fixed.
 * every source tag must be recognised (embedded tags -> fail closed).
 * scores must be bound: occurrence, evidence sha256, question sha256,
   instruction sha256, checkpoint id; non-finite/bool/mismatched -> fail closed.
   Missing scores are allowed (unit is unscored, never promoted).
 * dependency closure is NOT established by source-tag boundaries; movement
   needs allow_unverified_closure=True (recorded in the report), otherwise fail
   closed. Table/recovery blocks are not frozen by acquisition mechanism; callers may
   declare protected occurrences or caller-authenticated contiguous atomic groups
   (group moves intact; group score = max member score, all members must be scored).
 * post-checks: exact multiset/multiplicity of block bytes, separators identical in
   slot, identity-permutation reconstruction byte-exact, non-promoted relative order,
   tail/prefix/post-instruction bytes identical; any failure -> original request.
"""
from __future__ import annotations
import copy, hashlib, math
from typing import Any, Mapping
from repro.post_oracle.evidence_prioritization_segmented import _segments, _TAG

VERSION = 'offline_reparse_and_score_order'
PROMOTE_THRESHOLD = 0.0  # frozen: yes_logit - no_logit > 0  <=> P(yes) > P(no)
_sha = lambda s: hashlib.sha256(s.encode()).hexdigest()


class _Closed(Exception):
    pass


def _parse_main(msg: str):
    a, b, c = _segments(msg)
    tags = list(_TAG.finditer(msg))
    if msg.count('[ref_id=') != len(tags):
        raise _Closed('unrecognized_or_embedded_source_tag')
    region = msg[a:b]
    if any(m.start() < a or m.start() >= c for m in tags):
        raise _Closed('source_tag_outside_evidence_regions')
    ms = [m for m in tags if a <= m.start() < b]
    if not ms:
        raise _Closed('no_main_blocks')
    prefix = region[:ms[0].start() - a]
    blocks, gaps = [], []
    for i, m in enumerate(ms):
        end = (ms[i + 1].start() if i + 1 < len(ms) else b)
        raw = msg[m.start():end]
        body = raw.rstrip('\n')
        # A block must end at a recognised terminator; anything else after the
        # terminator is unrecognised non-evidence (or a split embedded tag)
        # that must not be attached to a movable block -> fail closed.
        # The final block of a region is delimited by the validated region boundary
        # (the 'Return STRICT JSON' marker), not by a terminator: real wires end a
        # structured table/visual block there without '---'.
        if i + 1 < len(ms) and not (body.endswith('---') or body.endswith(f'[/ref_id={m.group(1)}]')):
            raise _Closed('unrecognized_content_between_blocks_or_embedded_tag')
        blocks.append(body); gaps.append(raw[len(body):])
    return a, b, c, prefix, blocks, gaps


def _validate_scores(scores, blocks, gaps, expected):
    out = {}
    for k, rec in (scores or {}).items():
        if not isinstance(k, int) or not 0 <= k < len(blocks):
            raise _Closed('score_occurrence_out_of_range')
        v = rec.get('score') if isinstance(rec, Mapping) else None
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
            raise _Closed('invalid_score')
        # The scored text must be exactly the emitted block, optionally with its own
        # following separator slot (cached scores were computed on that form).
        scope = rec.get('evidence_scope', 'block')
        text = {'block': blocks[k], 'block+following_separator': blocks[k] + gaps[k]}.get(scope)
        if text is None or rec.get('evidence_sha256') != _sha(text):
            raise _Closed('score_evidence_hash_mismatch')
        for f in ('question_sha256', 'instruction_sha256', 'checkpoint'):
            if rec.get(f) != expected.get(f) or expected.get(f) is None:
                raise _Closed(f'score_binding_mismatch_{f}')
        out[k] = float(v)
    return out


def promote(request: Mapping[str, Any], *, scores=None, expected=None, enabled=False,
            allow_unverified_closure=False, protected=(), atomic_groups=(), score_order=False):
    """Return (request, report). Original request object itself is returned when disabled
    or when anything fails (fail closed)."""
    if not enabled:
        return request, {'version': VERSION, 'enabled': False, 'changed': False}
    rep = {'version': VERSION, 'enabled': True, 'changed': False, 'fail_closed': None,
           'dependency_closure': 'unverified: source-tag boundaries only'}
    try:
        msg = request['messages'][1]['content']
        if not isinstance(msg, str):
            raise _Closed('non_string_message')
        if not allow_unverified_closure:
            raise _Closed('dependency_closure_unverified')
        a, b, c, prefix, blocks, gaps = _parse_main(msg)
        n = len(blocks)
        if ''.join(msg[:a] + prefix + ''.join(x + g for x, g in zip(blocks, gaps)) + msg[b:]) != msg:
            raise _Closed('reconstruction_not_exact')
        sc = _validate_scores(scores, blocks, gaps, expected or {})
        prot = set(protected)
        if any(not isinstance(i, int) or not 0 <= i < n for i in prot):
            raise _Closed('invalid_protected_index')
        units, seen = [], set()
        for grp in atomic_groups:
            g = list(grp)
            if g != list(range(g[0], g[0] + len(g))) or len(g) < 2 or any(i in seen or not 0 <= i < n for i in g):
                raise _Closed('invalid_atomic_group')
            seen.update(g)
        gmap = {g[0]: list(g) for g in map(list, atomic_groups)}
        i = 0
        while i < n:
            m = gmap.get(i, [i]); units.append(m); i += len(m)
        eligible = []
        for u in units:
            if any(j in prot for j in u) or any(j not in sc for j in u):
                continue
            if max(sc[j] for j in u) > PROMOTE_THRESHOLD:
                eligible.append(u)
        if score_order:
            eligible.sort(key=lambda u: (-max(sc[j] for j in u), u[0]))
        promoted = [j for u in eligible for j in u]
        ps = set(promoted)
        order = promoted + [j for j in range(n) if j not in ps]
        newblocks = [blocks[j] for j in order]
        new_msg = msg[:a] + prefix + ''.join(x + g for x, g in zip(newblocks, gaps)) + msg[b:]
        # integrity checks
        rest = [j for j in order if j not in ps]
        if sorted(newblocks) != sorted(blocks) or len(new_msg) != len(msg):
            raise _Closed('multiset_or_length_failed')
        if rest != sorted(rest) or new_msg[:a] != msg[:a] or new_msg[b:] != msg[b:]:
            raise _Closed('order_or_fixed_region_failed')
        if _segments(new_msg) != (a, b, c):
            raise _Closed('boundaries_moved')
        try:
            _parse_main(new_msg)
        except Exception as e:
            raise _Closed('output_reparse_failed:' + str(e))
        rep.update({'n_main_blocks': n, 'n_scored': len(sc), 'promoted': promoted, 'order': order,
                    'n_units_promoted': len(eligible), 'changed': new_msg != msg})
        if not rep['changed']:
            return request, rep
        out = copy.deepcopy(dict(request)); out['messages'][1]['content'] = new_msg
        return out, rep
    except (_Closed, ValueError, KeyError, IndexError, TypeError, AttributeError) as e:
        rep['fail_closed'] = str(e) or type(e).__name__; rep['changed'] = False
        return request, rep
