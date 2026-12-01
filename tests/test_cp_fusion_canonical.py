from types import SimpleNamespace
from wattbot.cp_fusion_packer_v2 import fusion_preserving_select_and_pack_v2
from repro.stage16.fusion_packer_v2 import fusion_preserving_select_and_pack_v2 as historical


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
