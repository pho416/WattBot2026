from types import SimpleNamespace
from wattbot_research.cp_protected_expansion import apply_protected_post_pack_expansion
from wattbot.retrieval.expansion.protected import apply_protected_post_pack_expansion as historical


def test_protected_expansion_matches_historical():
    snippets = [SimpleNamespace(node_id='doc:p1:s1', text='middle')]
    lookup = {'doc:p1:s0': {'document_id': 'doc', 'page': 1, 'kind': 'sentence', 'text': 'before'}, 'doc:p1:s1': {'document_id': 'doc', 'page': 1, 'kind': 'sentence', 'text': 'middle'}, 'doc:p1:s2': {'document_id': 'doc', 'page': 1, 'kind': 'sentence', 'text': 'after'}}
    a, ar = historical(snippets, dense_count=0, node_lookup=lookup)
    b, br = apply_protected_post_pack_expansion(snippets, dense_count=0, node_lookup=lookup)
    assert ([vars(x) for x in a], ar) == ([vars(x) for x in b], br)
    assert b[0].text == 'before middle after' and snippets[0].text == 'middle'
