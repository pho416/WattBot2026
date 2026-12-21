"""Offline A/B/C counterfactual builder: whole-block vs contextualized-group promotion.

No inference, no network, no model download. Fixed seeds come from caller-supplied
annotations (mechanism diagnostics only; never deployable gold-free localization).

Unit of promotion
  B: the seed blocks themselves (whole-block promotion).
  C: each seed together with its *wire-literal vertical parent*: the unique other block
     with the same [ref_id] whose normalized body contains the seed's body verbatim and
     is strictly longer. Both are intact emitted blocks; nothing is split, shortened or
     duplicated. Children inside an already-atomic block (e.g. table rows/cells inside a
     Pinned-PDF table grid) need no extra movement: C == B.

Relation tier (reported, never upgraded): the frozen wire carries no producer node ids
or parent_id (see repro/stage18a/lineage.py final_evidence_manifest), so containment is
`wire_literal_byte_containment`, NOT `producer_authenticated`. No similarity or
shared-document inference is used; ambiguous (0 or >1) parents leave the seed alone.

Destination: promoted units go to the front of the main-context region, units ordered
by their first member's original position, members inside a unit in original order;
all non-promoted blocks keep their original relative order and separator slots.
"""
from __future__ import annotations

import collections
import copy
import hashlib
import re
import sys
from pathlib import Path

R = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(R), str(R / 'outputs/research/qwen_continuous_signal_audit_20261129')]
from offline_policy import _parse_main, _Closed  # noqa: E402  (existing strict V2 parser)
from wattbot.common import digest  # noqa: E402
from repro.post_oracle.evidence_prioritization_segmented import _segments  # noqa: E402

MAX_WIRE_BYTES = 256_000
TABLE_MARK = 'Pinned-PDF table grid'
_TAG = re.compile(r'\[ref_id=([^\]]*)\]')


def _norm_body(block: str) -> tuple[str, str]:
    t = _TAG.match(block)
    s = block[t.end():].strip()
    s = re.sub(r'\n---$', '', s)
    s = re.sub(r'\s*\[/ref_id=[^\]]*\]$', '', s)
    return t.group(1), re.sub(r'\s+', ' ', s.strip())


def wire_literal_relations(blocks):
    """Return {child_idx: {'parents': [...], 'status': ...}} for every block (0-based)."""
    nb = [_norm_body(b) for b in blocks]
    rel = {}
    for i, (r, t) in enumerate(nb):
        parents = [j for j, (r2, t2) in enumerate(nb)
                   if j != i and r2 == r and len(t2) > len(t) and t in t2]
        dups = [j for j, (r2, t2) in enumerate(nb) if j != i and t2 == t]
        rel[i] = {'parents': parents, 'duplicates': dups,
                  'status': ('unique_parent' if len(parents) == 1 else
                             'no_parent' if not parents else 'ambiguous_parents')}
    return rel


def units_for(seeds, rel, blocks, *, contextualize):
    """Disjoint promotion units (sorted index lists), ordered by first member."""
    groups = []
    for s in seeds:
        g = {s}
        if contextualize and TABLE_MARK not in blocks[s] and rel[s]['status'] == 'unique_parent':
            g.add(rel[s]['parents'][0])
        groups.append(g)
    merged = []
    for g in groups:                      # merge overlapping groups
        g = set(g)
        for m in [m for m in merged if m & g]:
            g |= m; merged.remove(m)
        merged.append(g)
    return sorted((sorted(g) for g in merged), key=lambda u: u[0])


def build_arm(request, seeds, *, contextualize, enabled=True):
    """Return (request, report). Original object returned when disabled or on any failure."""
    if not enabled:
        return request, {'enabled': False, 'changed': False}
    rep = {'enabled': True, 'changed': False, 'fail_closed': None}
    try:
        msg = request['messages'][1]['content']
        a, b, c, prefix, blocks, gaps = _parse_main(msg)
        n = len(blocks)
        if msg[:a] + prefix + ''.join(x + g for x, g in zip(blocks, gaps)) + msg[b:] != msg:
            raise _Closed('reconstruction_not_exact')
        if any(not isinstance(s, int) or not 0 <= s < n for s in seeds) or len(set(seeds)) != len(seeds):
            raise _Closed('invalid_seed')
        rel = wire_literal_relations(blocks)
        units = units_for(sorted(seeds), rel, blocks, contextualize=contextualize)
        promoted = [i for u in units for i in u]
        pset = set(promoted)
        order = promoted + [i for i in range(n) if i not in pset]
        new = msg[:a] + prefix + ''.join(blocks[i] + gaps[j] for j, i in enumerate(order)) + msg[b:]
        _check(msg, new, order, pset, (a, b, c), blocks, gaps)
        rep.update({'units': [[i + 1 for i in u] for u in units], 'promoted': [i + 1 for i in promoted],
                    'order_1based': [i + 1 for i in order], 'changed': new != msg})
        if not rep['changed']:
            return request, rep
        out = copy.deepcopy(dict(request)); out['messages'][1]['content'] = new
        return out, rep
    except (_Closed, ValueError, KeyError, IndexError, TypeError, AttributeError) as e:
        rep['fail_closed'] = str(e) or type(e).__name__
        return request, rep


def _check(msg, new, order, pset, seg, blocks, gaps):
    a, b, c = seg
    if len(new) != len(msg) or new[:a] != msg[:a] or new[b:] != msg[b:]:
        raise _Closed('fixed_region_or_length_changed')
    if _segments(new) != seg:
        raise _Closed('boundaries_moved')
    a2, b2, c2, p2, bl2, g2 = _parse_main(new)
    if collections.Counter(bl2) != collections.Counter(blocks) or g2 != gaps:
        raise _Closed('multiset_or_separator_slots_changed')
    if bl2 != [blocks[i] for i in order]:
        raise _Closed('strict_reparse_order_mismatch')
    rest = [i for i in order if i not in pset]
    if rest != sorted(rest):
        raise _Closed('non_promoted_order_changed')
    for i in range(len(blocks)):          # known structural dependency: table grids stay intact
        if TABLE_MARK in blocks[i] and blocks[i] not in bl2:
            raise _Closed('table_block_altered')


def occurrence_order(blocks, new_blocks):
    """Map each new position to its original index (FIFO for identical-text occurrences)."""
    q = collections.defaultdict(collections.deque)
    for i, t in enumerate(blocks):
        q[t].append(i)
    return [q[t].popleft() for t in new_blocks]


def token_len(x):
    return len(re.findall(r'\w+|[^\w\s]', x, re.UNICODE))


def movement(blocks, order):
    lens = [token_len(x) for x in blocks]
    old, acc = [], 0
    for v in lens:
        old.append(acc); acc += v
    new, acc = {}, 0
    for i in order:
        new[i] = acc; acc += lens[i]
    return {i: abs(old[i] - new[i]) for i in range(len(blocks))}, lens


def sha(s):
    return hashlib.sha256(s.encode()).hexdigest()
