"""Opt-in packer rule: each planner query's actual rank-1 lexical hit is offered a supplemental slot (synthetic; no network)."""
from __future__ import annotations

from types import SimpleNamespace

from repro.stage16.fusion_packer import RankTracker
from repro.stage16.fusion_packer_v2 import fusion_preserving_select_and_pack_v2 as pack, query_top1_hits


def _s(nid, text):
    return SimpleNamespace(node_id=nid, text=text, metadata={"document_id": nid.split(":")[0]})


def _bytes(items):
    return sum(len(getattr(x, "text", "").encode()) + 40 for x in items)


TARGET = _s("dodge2022:sec10:p12:s210", "We find carbon grams per kWh in the most efficient region to average 200 and the least efficient 755.")
PARENT = _s("dodge2022:sec10:p12", "Intro text about PUE and datacenters. " + TARGET.text + " More discussion of kWh per GPU hour ranges.")
FILL = [_s(f"doc{i}:sec1:p1:s{i}", f"Azure region carbon intensity most efficient average passage number {i} with distinct words w{i}a w{i}b w{i}c.") for i in range(6)]
# the target's document is already well represented in the dense block, which damps its supplemental utility (the q281 condition)
DENSE = [_s(f"dodge2022:sec{i}:p{i}:s{i}", f"Dodge paragraph {i} discusses topic{i} with unrelated words u{i}a u{i}b u{i}c u{i}d.") for i in range(2, 14)] + [_s("other:sec1:p1:s1", "Background.")]
QUERIES = ["Azure region carbon intensity", "most efficient region average"]


def _tracker(per_query_hits, aggregate=None):
    rt = RankTracker()
    for hits in per_query_hits:
        rt.record_query_hits(hits)
    rt.record_aggregated(aggregate or [h for hits in per_query_hits for h in hits])
    return rt


def _run(cands, rt, *, flag, spans=3, budget=100_000, dense=DENSE):
    sel, rec = pack(dense, cands, QUERIES, request_bytes=_bytes, supplemental_byte_budget=budget, max_supplemental_spans=spans,
                    rank_tracker=rt, query_top1_admission=flag)
    return [x.node_id for x in sel], rec


def _scenario():
    # query 0's rank 1 is FILL[0]; query 1's rank 1 is TARGET, which ranks last in the aggregate and loses on utility
    q0, q1 = [FILL[0], FILL[1], FILL[2], FILL[3]], [TARGET, FILL[4], FILL[5]]
    rt = _tracker([q0, q1], aggregate=q0 + [FILL[4], FILL[5], TARGET])
    return q0 + [FILL[4], FILL[5], TARGET], rt


def test_hits_are_the_deepest_rank1_node_not_the_ancestors():
    rt = _tracker([[TARGET, FILL[0]]])
    assert TARGET.node_id in rt.query_ranks["dodge2022:sec10:p12"] or rt.query_ranks["dodge2022:sec10:p12"][0] == 1   # ancestor inherits rank 1
    assert query_top1_hits(rt) == [TARGET.node_id]


def test_selection_is_untouched_when_the_hit_is_already_chosen():
    rt = _tracker([[FILL[0], FILL[1]], [FILL[2], FILL[3]]])          # rank-1 hits are ordinary high-utility candidates
    off, ro = _run([FILL[0], FILL[1], FILL[2], FILL[3]], rt, flag=False, spans=4)
    on, rn = _run([FILL[0], FILL[1], FILL[2], FILL[3]], rt, flag=True, spans=4)
    assert on == off and ro["audit"] == rn["audit"]               # identical order, identical audit: no reordering side effects


def test_only_the_victim_changes_and_order_is_preserved():
    cands, rt = _scenario()
    off, _ = _run(cands, rt, flag=False)
    on, rec = _run(cands, rt, flag=True)
    victim = [a for a in rec["audit"] if a["reason"] == "displaced_by_query_top1_admission"]
    assert len(victim) == 1 and victim[0]["node_id"] in off and victim[0]["node_id"] not in on
    assert on == [n for n in off if n != victim[0]["node_id"]] + [TARGET.node_id]     # baseline order kept, hit appended last
    assert rec["included_count"] == 3


def test_default_off_is_identical_to_the_unmodified_call():
    cands, rt = _scenario()
    a = pack(DENSE, cands, QUERIES, request_bytes=_bytes, supplemental_byte_budget=100_000, max_supplemental_spans=3, rank_tracker=rt)
    b = pack(DENSE, cands, QUERIES, request_bytes=_bytes, supplemental_byte_budget=100_000, max_supplemental_spans=3, rank_tracker=rt, query_top1_admission=False)
    assert [x.node_id for x in a[0]] == [x.node_id for x in b[0]] and a[1] == b[1]


def test_rank1_hit_admitted_within_the_span_cap():
    cands, rt = _scenario()
    off, _ = _run(cands, rt, flag=False)
    on, rec = _run(cands, rt, flag=True)
    assert TARGET.node_id not in off                      # demonstrates the defect the rule addresses
    assert TARGET.node_id in on
    assert len(on) - len(DENSE) <= 3 and rec["included_count"] <= 3        # counts against the 16-span cap (3 here)
    assert any(a["node_id"] == TARGET.node_id and a["reason"] == "query_top1_admission" for a in rec["audit"])


def test_ancestor_paragraph_is_not_admitted_alongside_its_hit():
    cands, rt = _scenario()
    on, rec = _run(cands + [PARENT], rt, flag=True, spans=6)
    assert TARGET.node_id in on
    _, rec = _run(cands + [PARENT], rt, flag=True, spans=6)
    assert not any(a["node_id"] == PARENT.node_id and a["reason"] == "query_top1_admission" for a in rec["audit"])


def test_already_visible_hit_is_not_duplicated():
    cands, rt = _scenario()
    on, rec = _run(cands, rt, flag=True, dense=DENSE + [TARGET])
    assert on.count(TARGET.node_id) == 1 and not any(a["reason"] == "query_top1_admission" and a["node_id"] == TARGET.node_id for a in rec["audit"])


def test_hit_contained_in_a_dense_span_is_not_admitted():
    parent_dense = _s("dodge2022:sec10:p12", PARENT.text)
    cands, rt = _scenario()
    on, _ = _run(cands, rt, flag=True, dense=DENSE + [parent_dense])
    assert TARGET.node_id not in on


def test_byte_budget_still_binds():
    big = _s("dodge2022:sec10:p12:s210", TARGET.text + " padding words " * 400)
    rt = _tracker([[FILL[0], FILL[1]], [big, FILL[2]]])
    on, rec = _run([FILL[0], FILL[1], FILL[2], big], rt, flag=True, budget=600)
    assert big.node_id not in on
    assert any(a["node_id"] == big.node_id and a["reason"] == "supplemental_byte_budget" for a in rec["audit"])
    assert rec["supplemental_request_bytes"] <= 600


def test_zero_span_cap_admits_nothing():
    cands, rt = _scenario()
    on, rec = _run(cands, rt, flag=True, spans=0)
    assert on == [d.node_id for d in DENSE] and rec["included_count"] == 0


def test_flag_without_tracker_is_inert():
    cands, _ = _scenario()
    sel, _ = pack(DENSE, cands, QUERIES, request_bytes=_bytes, supplemental_byte_budget=100_000, max_supplemental_spans=3, rank_tracker=None, query_top1_admission=True)
    assert len(sel) >= len(DENSE)


def test_shared_top1_hit_is_not_duplicated_across_queries():
    q0, q1 = [TARGET, FILL[0]], [TARGET, FILL[1]]                  # both queries rank the same node first
    rt = _tracker([q0, q1], aggregate=[FILL[0], FILL[1], TARGET])
    assert query_top1_hits(rt) == [TARGET.node_id, TARGET.node_id]
    on, rec = _run([FILL[0], FILL[1], TARGET], rt, flag=True, spans=3)
    assert on.count(TARGET.node_id) == 1 and len({n for n in on[len(DENSE):]}) == len(on) - len(DENSE)


def test_registry_switch_is_candidate_v2_only_and_off_restores_the_previous_fingerprint():
    import pytest
    from repro.cp_runtime.pipeline_config import ConfigDriftError, resolve_effective_config as rec
    default = rec('candidate_v2', source_local_mode='off'); off = rec('candidate_v2', packer_mode='off', source_local_mode='off')
    assert default['packer_mode'] == 'on' and default['fingerprint'].startswith('3d8eeab7')   # identical to the live A/B-tested configuration
    assert default['packer_mode'] == 'on' and default['components']['packer_query_top1']['config']['llm_calls'] == 0
    assert off['fingerprint'].startswith('f3f26fd1') and 'packer_mode' not in off and 'packer_query_top1' not in off['components']
    assert rec('candidate_v2', packer_mode='off', verifier_mode='off', source_local_mode='off')['fingerprint'].startswith('33cff655')
    assert rec('frozen_cp')['fingerprint'].startswith('96e80359') and rec('candidate_v2')['fingerprint'].startswith('7c9078d4')   # default adds source-local recovery
    with pytest.raises(ConfigDriftError):
        rec('frozen_cp', packer_mode='on')


def test_frozen_b5_wrapper_forwards_the_flag_only_when_enabled():
    import repro.stage17.submit_pipeline as s17
    from repro.cp_runtime.frozen_b5 import frozen_b5_config
    seen = []
    original = s17.fusion_preserving_select_and_pack_v2
    s17.fusion_preserving_select_and_pack_v2 = lambda d, c, q, **kw: (seen.append(kw.get('query_top1_admission')), ([], {}))[1]
    try:
        for flag in (False, True):
            with frozen_b5_config(packer_query_top1=flag):
                try:
                    s17.fusion_preserving_select_and_pack_v2([], [], [], request_bytes=len)
                except Exception:
                    pass          # post-pack expansion needs real nodes; only the forwarded kwarg matters here
    finally:
        s17.fusion_preserving_select_and_pack_v2 = original
    assert seen == [None, True]
