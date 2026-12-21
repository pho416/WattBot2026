from types import SimpleNamespace
from wattbot_research.cp_fusion_packer_v2 import fusion_preserving_select_and_pack_v2
from wattbot.retrieval.packing.packer import fusion_preserving_select_and_pack_v2 as historical


def test_fusion_packer_matches_historical_and_preserves_backbone():
    def snip(nid, doc, text):
        return SimpleNamespace(node_id=nid, text=text, metadata={'document_id': doc})
    dense = [snip('one:p1','one','A synthetic long evidence passage about units and results.')]
    candidates = [snip('two:p1','two','A second synthetic passage with measurement 42 units and context.')]
    kwargs = dict(request_bytes=lambda items: sum(len(x.text.encode())+40 for x in items), supplemental_byte_budget=2000)
    old, old_receipt = historical(dense, candidates, ['synthetic measurement units'], **kwargs)
    new, new_receipt = fusion_preserving_select_and_pack_v2(dense, candidates, ['synthetic measurement units'], **kwargs)
    assert [x.node_id for x in new] == [x.node_id for x in old]
    assert new_receipt == old_receipt and new[0] is dense[0]


def test_fusion_differential_for_budgets_and_overlaps():
    def snip(nid, doc, text):
        return SimpleNamespace(node_id=nid, text=text, metadata={'document_id': doc})
    dense = [snip('a:p1', 'a', 'A reference measurement uses 24 units in a synthetic example.')]
    candidates = [snip('a:p2', 'a', 'A reference measurement uses 24 units in a synthetic example.'), snip('a:p3', 'a', 'A reference measurement instead uses 25 units in another synthetic example.'), snip('b:p1', 'b', 'A separate document reports 57 units for the synthetic measurement.')]
    for budget in (0, 100, 300, 1000):
        kwargs = dict(request_bytes=lambda items: sum(len(x.text.encode())+40 for x in items), supplemental_byte_budget=budget)
        a, ar = historical(dense, candidates, ['synthetic measurement units'], **kwargs)
        b, br = fusion_preserving_select_and_pack_v2(dense, candidates, ['synthetic measurement units'], **kwargs)
        assert ([x.node_id for x in a], ar) == ([x.node_id for x in b], br)


def test_protected_fusion_connects_selection_and_expansion():
    from wattbot_research.cp_fusion_packer_v2 import select_protected_fusion
    s = SimpleNamespace(node_id='d:p1:s1', text='middle evidence passage contains 42 units', metadata={'document_id': 'd'})
    lookup = {f'd:p1:s{i}': {'document_id': 'd', 'page': 1, 'kind': 'sentence', 'text': text} for i, text in enumerate(('before evidence', s.text, 'after evidence'))}
    args = dict(request_bytes=lambda seq: sum(len(x.text)+40 for x in seq), supplemental_byte_budget=500, max_supplemental_spans=16, rank_tracker=None, c2_requirement_terms=None, node_lookup=lookup)
    selected, receipt = select_protected_fusion([], [s], ['middle evidence units'], **args)
    assert len(selected) == 1 and selected[0].node_id == s.node_id
    assert selected[0].text == 'before evidence ' + s.text + ' after evidence'
    assert receipt['protected_expansion']['original_selected_ids_preserved']
