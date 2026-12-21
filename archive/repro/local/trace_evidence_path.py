"""Replay saved query plans through the pinned native store; zero API dispatch."""
import asyncio
from collections import deque
import json
import os
from pathlib import Path
import shutil
import sys
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT), str(Path(__file__).parent)]
from canonical_offline import zero_dispatch
from wattbot.native import kohaku_live
from wattbot.common import file_hash
from wattbot.corpus.store import Corpus
from wattbot.native.kohaku_recovery import TargetedQueryPlanner
from wattbot.generation.openrouter_resume import WaferLimit
from wattbot.native.submission_run import close_native_store

OUT = ROOT / 'outputs/research/semantic_evidence_program/step6/diagnosis_20261118'
RUNTIME = ROOT / 'outputs/research/semantic_evidence_program/step6/run_20261118T062602Z/runtime3'
ALLOCATION = ROOT / 'outputs/research/backbone_api_budget/allocations/canonical_3cf31efcf743a61504b9'


async def trace():
    source = ROOT / 'outputs/research/backbone_duel_20261114/kohaku_index/native.db'
    working = OUT / 'native_working_copy'
    working.mkdir(exist_ok=True)
    shutil.copyfile(source, working / 'native.db')
    assert file_hash(working / 'native.db') == file_hash(source)
    corpus = Corpus.load(ROOT)
    config = json.loads((ROOT / 'configs/inference/candidate.json').read_text())
    class NoProvider:
        def call(self, *a, **kw):
            raise AssertionError('No provider dispatch during offline evidence tracing')
    module, pipeline = kohaku_live.pipeline(ROOT, ROOT / 'outputs/research/linux_migration_20261115/upstream/kohaku',
                                         working, NoProvider(), WaferLimit(**config['limits']), 'offline_trace')
    receipt = {'native_db_sha256': file_hash(source), 'indexed_sources': {}, 'stages': []}
    try:
        for doc in ('gao2025', 'dodge2022'):
            pending = deque([doc]); nodes = []; seen = set()
            while pending:
                identifier = pending.popleft()
                if identifier in seen:
                    continue
                seen.add(identifier)
                node = await pipeline.store.get_node(identifier)
                pending.extend(node.child_ids)
                if ('Gemma2' in node.text or '6.1 billion' in node.text or
                        doc == 'gao2025' and 'BLOOM' in node.text):
                    nodes.append({'id': node.node_id, 'kind': node.kind.value, 'metadata': node.metadata,
                                  'text': node.text, 'children': node.child_ids})
            receipt['indexed_sources'][doc] = {'traversed_nodes': len(seen), 'matching_nodes': nodes}
        for identifier, plan_number, proof_numbers in [('q222', 1, [3, 4]), ('q243', 5, [7, 8])]:
            prompts = [json.loads(json.loads((ALLOCATION / f'request-{n:04d}.json').read_text())['messages'][-1]['content']) for n in proof_numbers]
            plan_response = json.loads((ALLOCATION / f'response-{plan_number:04d}.json').read_text())
            initial_queries = json.loads(plan_response['choices'][0]['message']['content'])['queries']
            recovery = json.loads(json.loads((ALLOCATION / f'response-{proof_numbers[0]:04d}.json').read_text())['choices'][0]['message']['content'])['recovery_queries']
            for phase, queries in [('initial', initial_queries), ('recovery', recovery)]:
                pipeline._planner = TargetedQueryPlanner(queries)
                searches = []
                original_search = pipeline.store.search
                async def search(vector, **kwargs):
                    matches = await original_search(vector, **kwargs)
                    extended = await original_search(vector, k=128, kinds=kwargs['kinds'])
                    searches.append({'top_k': kwargs['k'], 'matches': [{'id':m.node.node_id, 'doc':m.node.metadata.get('document_id'),
                        'page':m.node.metadata.get('page'), 'score':float(m.score)} for m in matches],
                        'gao_candidates_to_128': [{'rank':i+1,'id':m.node.node_id,'score':float(m.score)} for i,m in enumerate(extended) if m.node.metadata.get('document_id') == 'gao2025']})
                    return matches
                pipeline.store.search = search
                result = await pipeline.retrieve(prompts[0]['question']['question'])
                pipeline.store.search = original_search
                selected = [{'id':s.node_id, 'doc':s.metadata.get('document_id'), 'page':s.metadata.get('page'), 'text':s.text} for s in result.snippets]
                receipt['stages'].append({'id': identifier, 'phase':phase, 'queries':queries, 'searches':searches,
                    'reranked_matches':[m.node.node_id for m in result.matches], 'selected_snippets':selected,
                    'saved_prompt_packet_ids':[s['id'] for s in prompts[0 if phase=='initial' else 1]['original_sources']]})
                (OUT / 'INDEX_RETRIEVAL_PATH.json').write_text(json.dumps(receipt, indent=2), encoding='utf-8')
                print(identifier, phase, 'queries', len(queries), 'selected',len(selected), 'gao', sum(s['doc']=='gao2025' for s in selected), flush=True)
    finally:
        close_native_store(pipeline)
    print('OFFLINE_NATIVE_PATH_TRACE_COMPLETE', flush=True)


def main():
    os.environ.update(HF_HOME=str(RUNTIME/'model_runtime_cache'), HF_HUB_CACHE=str(RUNTIME/'model_runtime_cache/hub'),
        HF_MODULES_CACHE=str(RUNTIME/'model_runtime_cache/modules'), HF_HUB_OFFLINE='1', TRANSFORMERS_OFFLINE='1',
        HF_HUB_DISABLE_TELEMETRY='1', CUDA_VISIBLE_DEVICES='', OMP_NUM_THREADS='4', MKL_NUM_THREADS='4',
        OPENROUTER_API_KEY='offline-no-dispatch')
    old = kohaku_live.workspace_path
    asset = json.loads((ROOT / 'outputs/research/backbone_duel_20261114/jina_snapshot.json').read_text())
    with patch.object(kohaku_live, 'workspace_path', lambda root,value: RUNTIME/'local_model_snapshot' if str(value)==asset['snapshot'] else old(root,value)), zero_dispatch():
        asyncio.run(trace())


if __name__ == '__main__':
    main()
