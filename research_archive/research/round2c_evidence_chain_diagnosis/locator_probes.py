"""Existing retrieval source comparators only; no new production mechanism."""
import asyncio
import os
import shutil
from pathlib import Path

import numpy as np
from wattbot.api_budget import ModelLimit
from wattbot.common import file_hash
from wattbot.diagnostic_trace import PipelineDiagnostics, node_receipt
from wattbot.kohaku_live import pipeline
from wattbot.kohaku_recovery import TargetedQueryPlanner
from wattbot.production_run import configure_native_environment
from wattbot.scientific_run import read
from wattbot.sparse import Retriever
from wattbot.storage import save
from replay import NoPaidCalls

ROOT=Path(__file__).resolve().parents[3]
OUT=Path(__file__).resolve().parent


async def main():
    configure_native_environment(ROOT);os.environ['OPENROUTER_API_KEY']='OFFLINE_NO_DISPATCH'
    original=Path(read(ROOT/'outputs/submission/trial_01/protocol.json')['index'])/'native.db'
    before=file_hash(original)
    working=OUT/'replay_index'
    working.mkdir(exist_ok=True)
    if not (working/'native.db').exists():
        shutil.copy2(original,working/'native.db')
    if file_hash(working/'native.db') != before:
        raise RuntimeError('Reconstructed native index differs from authenticated source')
    reference=ROOT/'outputs/research/linux_migration_20261115/upstream/kohaku'
    module,base=pipeline(ROOT,reference,OUT/'replay_index',NoPaidCalls(),
        ModelLimit('deepseek/deepseek-v4.1-flash-1017','.038','.500',1048576,max_request_bytes=512000),'offline')
    trace=PipelineDiagnostics();observed=trace.attach(base)
    observed._planner=TargetedQueryPlanner(['Google Gemma2','BLOOM training emissions'])
    result=await observed.retrieve(read(ROOT/'outputs/research/round2b_paired_pilot/inputs.json')[2]['question'])
    raw=[item for event in trace.events if event['stage']=='initial_dense_candidates' for item in event['candidates']]
    target=await base.store.get_node('gao2025:sec21:p44')
    sparse=Retriever(ROOT/'indexes/bm25')
    probes=[]
    for query in ['Gemma2','Google Gemma2','Gemma2 BLOOM training emissions tCO2e',
                  'parameters cloud training emissions benchmark']:
        found=sparse.search(query,top_k=10,deduplicate=True)
        probes.append({'query':query,'documents':[{'doc_id':row['doc_id'],'chunk_id':row['chunk_id'],
            'page':row.get('page'),'score':row['score']} for row in found]})
        print(query,[row['doc_id'] for row in found],flush=True)
    fts=await base.store.search_bm25('Gemma2',k=10)
    if file_hash(original)!=before:raise ValueError('Original index changed')
    save(OUT/'LOCATOR_PROBE_RESULTS.json',{'new_offline_observations':True,'paid_calls':0,
        'original_index_unchanged':True,'native_entity_decomposition_queries':['Google Gemma2','BLOOM training emissions'],
        'native_raw_candidates':raw,'native_final_context':[node_receipt(node) for node in result.snippets],
        'gao_in_native_initial':any(row['doc_id']=='gao2025' for row in raw),
        'gao_vector_verified':{'node':node_receipt(target),'dimension':len(target.embedding),
            'finite':bool(np.isfinite(target.embedding).all()),'norm':float(np.linalg.norm(target.embedding))},
        'native_fts_exists':base.store.has_bm25_index(),'native_fts_hits':[node_receipt(match.node) for match in fts],
        'existing_sparse_probes':probes,'existing_sparse_index_id':sparse.manifest['index_id'],
        'source_contract':'Sparse parsed chunks are document locators only; no guessed mapping to native spans or oracle document injection'})
    print('Native decomposition Gao hit',any(row['doc_id']=='gao2025' for row in raw),flush=True)


if __name__=='__main__':asyncio.run(main())
