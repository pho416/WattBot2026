import asyncio
from types import SimpleNamespace
from wattbot.contracts import Question
from wattbot_research.diagnostic_trace import PipelineDiagnostics
from test_scientific import packet


def test_native_trace_does_not_change_matches_or_pipeline():
    node=SimpleNamespace(node_id='p1',parent_id='s1',text='Original evidence.',metadata={'document_id':'doc','page':2})
    match=SimpleNamespace(node=node,score=.75)
    class Store:
        async def search(self,*args,**kwargs):return [match,match]
        async def get_context(self,*args,**kwargs):return [node]
    class Pipeline:
        def __init__(self):self._store=Store()
        @property
        def store(self):return self._store
        def _deduplicate_matches(self,matches):return matches[:1]
        def _rerank_matches(self,matches):return matches
    original=Pipeline();trace=PipelineDiagnostics();trace.begin(Question('fixture','Energy in 2022?','kWh'))
    observed=trace.attach(original)
    matches=asyncio.run(observed.store.search([0],k=16))
    retained=observed._rerank_matches(observed._deduplicate_matches(matches))
    assert retained==[match] and match.score==.75
    assert original._store is not observed._store
    assert trace.events[1]['stage']=='initial_dense_candidates'
    assert trace.events[2]['duplicate_occurrences_removed']==1
    assert trace.events[2]['rejected'][0]['reason']=='duplicate_node_id'
    assert trace.events[3]['after'][0]['page']==2


def test_source_scope_logging_and_explicit_truncation(tmp_path):
    trace=PipelineDiagnostics(tmp_path,maximum_events=2)
    question=Question('fixture','Cedar energy in 2022?','kWh');trace.begin(question)
    source=packet('Cedar used 4 kWh in 2022.')
    trace.packed_prompt(question,[source],'unchanged prompt')
    trace.record('extra')
    trace.commit()
    assert trace.receipt()['complete'] is False and trace.dropped_events==1
    assert trace.events[1]['packets'][0]['question_scope_mentions']==['2022']
    assert (tmp_path/'fixture.json').exists()
