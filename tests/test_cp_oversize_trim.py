from types import SimpleNamespace

import pytest

from repro.native_a_vs_bd_c2.eval import Builder


class _Retrieval:
    def __init__(self, snippets):
        self.snippets = snippets


def _fake(size_per_snippet=10_000):
    """A builder stub whose request size is n_snippets * size_per_snippet (+1000 overhead)."""
    b = SimpleNamespace()
    b.BASE_LIMIT_BYTES, b.BASE_TARGET_BYTES = Builder.BASE_LIMIT_BYTES, Builder.BASE_TARGET_BYTES
    b.c2 = SimpleNamespace(request_bytes=lambda body: body['n'] * size_per_snippet + 1000)
    b.native_body = lambda q, retrieval: {'n': len(retrieval.snippets)}
    return b


def _ctx(n):
    snips = [SimpleNamespace(node_id=f'n{i}') for i in range(n)]
    return {'A_native': _Retrieval(snips[:n]), 'D_P': _Retrieval(snips)}


def test_within_limit_is_untouched():
    b, ctx = _fake(), _ctx(20)                       # 201 000 B <= 256 000
    out, body, rc = Builder._trim_oversize_base(b, SimpleNamespace(id='q'), ctx, {'n': 20}, 'D_P')
    assert out is ctx and body == {'n': 20} and rc is None


def test_oversize_context_is_trimmed_from_the_tail_to_the_target_and_input_is_not_mutated():
    b, ctx = _fake(), _ctx(30)                       # 301 000 B > limit
    out, body, rc = Builder._trim_oversize_base(b, SimpleNamespace(id='q'), ctx, {'n': 30}, 'D_P')
    kept = [s.node_id for s in out['D_P'].snippets]
    assert rc['trimmed'] and len(kept) == 21 and kept == [f'n{i}' for i in range(21)]       # 211 000 B <= 216 000
    assert rc['dropped_node_ids'] == [f'n{i}' for i in range(29, 20, -1)] and rc['base_bytes_after'] <= Builder.BASE_TARGET_BYTES
    assert len(ctx['D_P'].snippets) == 30 and b.c2.request_bytes(body) <= Builder.BASE_TARGET_BYTES
    assert out['A_native'] is ctx['A_native']                                                 # other contexts untouched


def test_never_trims_below_one_snippet():
    b, ctx = _fake(size_per_snippet=300_000), _ctx(5)
    out, _, rc = Builder._trim_oversize_base(b, SimpleNamespace(id='q'), ctx, {'n': 5}, 'A_native')
    assert len(out['A_native'].snippets) == 1 and rc['trimmed']
