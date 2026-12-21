from types import SimpleNamespace
import pytest
from wattbot_research.cp_retrieval import native_retrieval_receipt


def test_native_nodes_preserve_identity_and_order():
    snippets = [SimpleNamespace(node_id='a:p1', text='one', metadata={'document_id': 'a', 'page': 1}), SimpleNamespace(node_id='b:p1', text='two', metadata={'document_id': 'b', 'page': 2})]
    result = native_retrieval_receipt(SimpleNamespace(snippets=snippets))
    assert [r['node_id'] for r in result['retrieved_nodes']] == ['a:p1', 'b:p1']
    assert 'visible_node_ids' not in result


def test_conflicting_node_identity_rejected():
    snippets = [SimpleNamespace(node_id='x', text='t', metadata={'document_id': doc}) for doc in ('a', 'b')]
    with pytest.raises(ValueError, match='multiple documents'):
        native_retrieval_receipt(SimpleNamespace(snippets=snippets))
