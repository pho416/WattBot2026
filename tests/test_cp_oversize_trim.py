from types import SimpleNamespace

from repro.native_a_vs_bd_c2.eval import Builder


class _R:
    def __init__(self, snippets):
        self.snippets = snippets


def _fake(per=10_000):
    b = SimpleNamespace(BASE_LIMIT_BYTES=Builder.BASE_LIMIT_BYTES, BASE_TARGET_BYTES=Builder.BASE_TARGET_BYTES)
    b.c2 = SimpleNamespace(request_bytes=lambda body: len(body) * per + 1000)
    b.native_body = lambda q, r: [s.node_id for s in r.snippets]          # "body" = id list; size = len * per + 1000
    return b


def _ctx(a_ids, d_ids):
    mk = lambda ids: _R([SimpleNamespace(node_id=i) for i in ids])
    return {'A_native': mk(a_ids), 'D_P': mk(d_ids), 'other': object()}


def _run(a_ids, d_ids, per=10_000):
    b, ctx = _fake(per), _ctx(a_ids, d_ids)
    a_body, d_body = b.native_body(None, ctx['A_native']), b.native_body(None, ctx['D_P'])
    return b, ctx, Builder._trim_oversize_contexts(b, SimpleNamespace(id='q'), ctx, a_body, d_body)


def _ids(r):
    return [s.node_id for s in r.snippets]


def test_within_limit_is_untouched():
    a = [f'a{i}' for i in range(10)]
    b, ctx, (out, ab, db, rc) = _run(a, a + ['x1', 'x2'])
    assert out is ctx and rc is None


def test_oversize_dp_only_loses_supplemental_tail_and_keeps_dense_subset():
    a = [f'a{i}' for i in range(15)]                     # 151 000 B (fits)
    d = a + [f's{i}' for i in range(15)]                 # 301 000 B (oversize)
    b, ctx, (out, ab, db, rc) = _run(a, d)
    assert _ids(out['A_native']) == a and set(_ids(out['A_native'])) <= set(_ids(out['D_P']))
    assert _ids(out['D_P']) == a + [f's{i}' for i in range(6)] and rc['dropped_from_A_native_and_D_P'] == []     # 211 000 B <= 216 000
    assert b.c2.request_bytes(db) <= Builder.BASE_TARGET_BYTES and len(ctx['D_P'].snippets) == 30


def test_oversize_dense_context_is_cut_in_both_and_subset_holds_even_with_repeated_ids():
    a = [f'a{i}' for i in range(26)] + ['a0']            # one id repeated in the tail: 271 000 B
    d = a + ['s1', 's2']
    b, ctx, (out, ab, db, rc) = _run(a, d)
    ka, kd = _ids(out['A_native']), _ids(out['D_P'])
    assert set(ka) <= set(kd) and 'a0' in kd and b.c2.request_bytes(ab) <= Builder.BASE_TARGET_BYTES
    assert len(ctx['A_native'].snippets) == 27 and out['other'] is ctx['other']          # input not mutated


def test_never_trims_below_one_snippet():
    b, ctx, (out, ab, db, rc) = _run(['a', 'b', 'c'], ['a', 'b', 'c', 'x'], per=300_000)
    assert len(out['A_native'].snippets) == 1 and rc['trimmed']
