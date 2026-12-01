"""Native retrieval receipt adapter for opt-in CP construction.

This exposes retrieved identities; CP's historical fusion/packing stage still
must determine which nodes are visible before recovery uses the receipt.
"""
from collections.abc import Mapping


def native_retrieval_receipt(retrieval):
    snippets = getattr(retrieval, 'snippets', None)
    if not isinstance(snippets, (list, tuple)):
        raise ValueError('native retrieval snippets required')
    result, seen = [], {}
    for snippet in snippets:
        node_id = getattr(snippet, 'node_id', None)
        metadata = getattr(snippet, 'metadata', None)
        text = getattr(snippet, 'text', None)
        if not isinstance(node_id, str) or not node_id or not isinstance(metadata, Mapping):
            raise ValueError('native snippet identity and metadata required')
        doc_id = metadata.get('document_id')
        if not isinstance(doc_id, str) or not doc_id or not isinstance(text, str):
            raise ValueError('native snippet document and text required')
        if node_id in seen and seen[node_id] != doc_id:
            raise ValueError('native node maps to multiple documents')
        seen[node_id] = doc_id
        result.append({'node_id': node_id, 'document_id': doc_id, 'text': text,
                       'page': metadata.get('page'), 'metadata': dict(metadata)})
    return {'retrieved_nodes': result}
