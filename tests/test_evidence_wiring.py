"""Recovery wiring contracts; no model/network or answer-key access."""
import asyncio
from dataclasses import replace
from types import SimpleNamespace

import pytest

from wattbot.contracts import ContractError, Question
from wattbot.native.kohaku_recovery import PAGE_RECOVERY_LIMITS, pack_recovery, recover_incomplete, recover_geometry_tables
from wattbot.grounding.scientific import refine
from test_scientific import packet


QUESTION = Question('fixture', 'What is the cloud benchmark model parameter count?', 'parameters')


def test_direct_retrieval_pages_are_checked_before_hierarchy_complement():
    calls = []
    sources = [replace(packet('Source page.'), doc_id=doc, id=doc) for doc in ('a', 'b', 'z')]
    corpus = SimpleNamespace(documents={p.doc_id: {'source_sha256': p.source_sha256} for p in sources},
        recover_tables=lambda doc, page, **kwargs: calls.append((doc, page)) or [])
    _, receipt = recover_geometry_tables(QUESTION, corpus, sources, {}, preferred_pages={('z', 1)})
    assert calls == [('z', 1), ('a', 1)]
    assert len(receipt['eligible_pages']) == 2


def test_geometry_and_substance_share_one_budget_before_navigation():
    original = packet('Original context.')
    additions = [replace(packet(f'Page {i}'), id=f'nav{i}') for i in range(23)]
    geometry = replace(packet('Source-verified structure.'), id='geometry',
                       source_kind='original_pdf_geometry_table')
    before = list(additions)
    selected, receipt = pack_recovery(QUESTION, [original], additions + [geometry],
        prompt_builder=lambda q, ps: '\n'.join(p.text for p in ps))
    assert selected[0] == geometry
    assert len(selected) == PAGE_RECOVERY_LIMITS['packets']
    assert receipt['total_new_prompt_bytes'] <= PAGE_RECOVERY_LIMITS['new_prompt_bytes']
    assert additions == before and original not in selected
    assert len(receipt['rejected_packets']) == 18


def test_packer_checks_actual_request_deduplicates_and_skips_oversize():
    original = packet('Original context.')
    huge = replace(packet('Cloud ' * 40000), id='huge')
    rejected = replace(packet('Rejected source.'), id='rejected')
    retained = replace(packet('Small source.'), id='retained')
    def check(prompt):
        if 'Rejected source.' in prompt:
            raise ContractError('Request contract failed')
    selected, receipt = pack_recovery(QUESTION, [original],
        [original, huge, rejected, retained, retained], request_check=check)
    assert selected == [retained]
    assert {r['reason'] for r in receipt['rejected_packets']} == {'new_prompt_byte_cap', 'request_contract'}


def test_question_to_second_proof_recovers_late_retrieved_document(monkeypatch):
    """The source is already retrieved, but its measurement page was absent."""
    import wattbot.native.kohaku_recovery as recovery
    sources, nodes = [], {}
    for i in range(12):
        doc = f'doc{i}'
        sources.append(replace(packet('Retrieved source navigation.'), id=f'old{i}', doc_id=doc))
        meta = {'document_id': doc, 'source_sha256': 'a' * 64, 'page': 1}
        nodes[doc] = SimpleNamespace(node_id=doc, kind=SimpleNamespace(value='document'),
            child_ids=[doc + ':page'], metadata=meta)
        nodes[doc + ':page'] = SimpleNamespace(node_id=doc + ':page', kind=SimpleNamespace(value='paragraph'),
            text=('Cloud benchmark model parameter count is 8 billion.' if i == 11 else 'Other observations.'),
            child_ids=[], metadata=meta)
    class Store:
        async def get_node(self, identifier): return nodes[identifier]
        async def get_context(self, identifier, **kwargs): return [nodes[identifier]]
    async def native(*args):
        assert args[-1] == ['model-generated source query']
        return [replace(packet(f'Native unrelated {i}.'), id=f'extra{i}', doc_id='doc0') for i in range(23)], {}
    monkeypatch.setattr(recovery, 'recover_native', native)
    corpus = SimpleNamespace(documents={p.doc_id: {'source_sha256': 'a' * 64} for p in sources})
    completions = []
    def complete(system, prompt):
        completions.append(prompt)
        return {'content': ('{"status":"insufficient","missing":["parameter count"],'
            '"recovery_queries":["model-generated source query"]}' if len(completions) == 1 else
            '{"status":"answer"}')}
    def recover(raw, packets, issues):
        extra, trace = asyncio.run(recover_incomplete(SimpleNamespace(store=Store()), QUESTION, corpus,
            raw, packets, issues, {}, question_page_recovery=True, operand_query_fallback=True))
        packed, receipt = pack_recovery(QUESTION, packets, extra)
        assert len(packed) <= 6
        assert trace['question_page_recovery']['visited_nodes'] <= 2048
        return packed, receipt
    def evaluate(raw, question, packets):
        if raw['status'] == 'insufficient': return None
        assert any(p.doc_id == 'doc11' and '8 billion' in p.text for p in packets)
        return {'status': 'answer', 'submission': {'answer_value': 'offline-fixture'}}
    result = refine(QUESTION, {'submission': {}}, sources, complete,
                    recover_proof=recover, proof_evaluator=evaluate)
    assert len(completions) == 2 and result['status'] == 'answer'
    assert all(p.id in {e['id'] for e in result['evidence']} for p in sources)
