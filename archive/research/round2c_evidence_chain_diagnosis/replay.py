"""New offline retrieval observations on frozen sources; no LLM dispatch."""
import asyncio
import json
import os
from pathlib import Path
import shutil

from wattbot.api_budget import ModelLimit
from wattbot.common import file_hash
from wattbot.contracts import ContractError, Question
from wattbot.diagnostic_trace import PipelineDiagnostics, node_receipt
from wattbot.kohaku_recovery import TargetedQueryPlanner
from wattbot.kohaku_live import pipeline
from wattbot.production_run import configure_native_environment
from wattbot.scientific_run import read
from wattbot.source_selection import rate_recovery_queries
from wattbot.storage import save

ROOT=Path(__file__).resolve().parents[3]
OUT=Path(__file__).resolve().parent


class NoPaidCalls:
    def call(self,*args,**kwargs):
        raise ContractError('Offline retrieval replay forbids every LLM dispatch')


async def main():
    configure_native_environment(ROOT)
    os.environ['OPENROUTER_API_KEY']='OFFLINE_NO_DISPATCH'
    original=Path(read(ROOT/'outputs/submission/trial_01/protocol.json')['index'])/'native.db'
    before=file_hash(original)
    copy_index=OUT/'replay_index';copy_index.mkdir(exist_ok=True)
    if not (copy_index/'native.db').exists():shutil.copy2(original,copy_index/'native.db')
    reference=ROOT/'outputs/research/linux_migration_20261115/upstream/kohaku'
    module,base=pipeline(ROOT,reference,copy_index,NoPaidCalls(),
        ModelLimit('deepseek/deepseek-v4.1-flash-1017','.038','.500',1048576,max_request_bytes=512000),'offline')
    inputs=read(ROOT/'outputs/research/round2b_paired_pilot/inputs.json')
    questions={row['id']:Question.from_dict(row) for row in inputs}
    experiments=[('q222_same_pilot_query',questions['q222'],[questions['q222'].question],'gao2025'),
        ('q222_question_entity_metric_probe',questions['q222'],['Gemma2 BLOOM training emissions tCO2e'],'gao2025'),
        ('q243_original_question',questions['q243'],[questions['q243'].question],'dodge2022'),
        ('q133_existing_rate_queries',questions['q133'],rate_recovery_queries(questions['q133']),'griggs2024')]
    results=[]
    for name,question,queries,target in experiments:
        trace=PipelineDiagnostics();trace.begin(question)
        observed=trace.attach(base)
        observed._planner=TargetedQueryPlanner(queries)
        trace.record('offline_query_plan',queries=queries,origin='predeclared question-only probe; no gold document/value in query')
        retrieval=await observed.retrieve(question.question)
        trace.record('final_native_context',nodes=[node_receipt(snippet) for snippet in retrieval.snippets])
        raw=[item for event in trace.events if event['stage']=='initial_dense_candidates' for item in event['candidates']]
        selected=[dict(node_receipt(snippet),text=snippet.text) for snippet in retrieval.snippets]
        save(OUT/f'{name}.json',{'new_offline_observation_not_historical':True,'queries':queries,
            'target_document_is_development_diagnostic_only':target,'raw_candidates':raw,
            'final_context':selected,'trace':trace.receipt(),
            'target_in_initial_candidates':any(item['doc_id']==target for item in raw),
            'target_in_final_context':any(item['doc_id']==target for item in selected)})
        results.append({'name':name,'initial_target_hits':sum(item['doc_id']==target for item in raw),
            'final_target_hits':sum(item['doc_id']==target for item in selected),
            'target_initial_node_ids':[item['node_id'] for item in raw if item['doc_id']==target]})
        print(results[-1],flush=True)
    if file_hash(original)!=before:raise ContractError('Original native index changed')
    save(OUT/'OFFLINE_RETRIEVAL_SUMMARY.json',{'observations':results,'original_index_sha256':before,
        'original_index_unchanged':True,'paid_calls':0,'new_index_built':False,
        'planner_deviation':'Explicit saved/question-derived queries; all native retrieval/embedding/ranking/expansion settings unchanged'})


if __name__=='__main__':asyncio.run(main())
