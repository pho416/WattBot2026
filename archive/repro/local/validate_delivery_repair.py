"""Replay frozen dense recovery, then real native hierarchy/PDF/prompt assembly."""
import asyncio
from copy import deepcopy
from dataclasses import asdict
from functools import partial
import json
from pathlib import Path
import shutil
import sys
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT), str(Path(__file__).parent)]
from canonical_offline import zero_dispatch
from wattbot.contracts import EvidencePacket, Question, SourceSpan
from wattbot.corpus.store import Corpus
from wattbot.common import file_hash
from wattbot.native.kohaku_live import upstream
from wattbot.native import kohaku_recovery as recovery
from wattbot.grounding.scientific import native_packets, numbers
from wattbot.retrieval.source_selection import source_prompt, evaluate_source_bound
from wattbot.grounding.operand_verification import verify_operand_bindings
from wattbot.generation.openrouter_resume import WaferLimit
from wattbot.native.submission_run import close_native_store

OUT = ROOT / 'outputs/research/semantic_evidence_program/step6/diagnosis_20261118'
OLD = ROOT / 'outputs/runs/step6_live_20261118_v2'


async def run():
    corpus = Corpus.load(ROOT)
    upstream(ROOT / 'outputs/research/linux_migration_20261115/upstream/kohaku')
    from kohakurag.datastore import KVaultNodeStore
    source = ROOT / 'outputs/research/backbone_duel_20261114/kohaku_index/native.db'
    working = OUT / 'delivery_working_copy'
    working.mkdir(exist_ok=True)
    shutil.copyfile(source, working / 'native.db')
    assert file_hash(working / 'native.db') == file_hash(source)
    pipeline = SimpleNamespace(store=KVaultNodeStore(working/'native.db', dimensions=1024))
    limits = WaferLimit(**json.loads((ROOT/'configs/inference/candidate.json').read_text())['limits'])
    def check(q, prompt):
        limits.request({'model':limits.model,'messages':[{'role':'user','content':prompt}], 'max_tokens':8192,
                        'provider':{'max_price':{'request':'0'}}})
    results = []
    try:
        for identifier, first, second in [('q222',3,4),('q243',7,8)]:
            before = json.loads((OUT/f'prompt_{first:04d}.json').read_text())
            second_prompt = json.loads((OUT/f'prompt_{second:04d}.json').read_text())
            q = Question.from_dict(before['question'])
            packets = []
            for s in before['original_sources']:
                text = ''.join(l['text'] for l in s['lines'])
                packets.append(EvidencePacket(s['id'],s['doc_id'],s['id'][7:],s['page'],
                    corpus.documents[s['doc_id']]['source_sha256'],text,[SourceSpan(0,len(text),text)],source_kind=s['source_kind']))
            record = json.loads((OLD/'questions'/(identifier+'.json')).read_text())
            raw = record['proof_attempts'][0]['raw_proof']
            frozen_trace = record['recovery_trace']
            async def frozen_dense(*args):
                return native_packets({'evidence': frozen_trace['evidence']},corpus), deepcopy(frozen_trace)
            builder = partial(source_prompt,ROOT)
            with patch.object(recovery,'recover_native',frozen_dense):
                extra, trace = await recovery.recover_incomplete(pipeline,q,corpus,raw,packets,[],{},
                    question_page_recovery=True,prompt_builder=builder,request_check=partial(check,q),operand_query_fallback=True)
            geometry, geometry_trace = recovery.recover_geometry_tables(q,corpus,packets+extra,{},
                prompt_builder=builder,request_check=partial(check,q),
                preferred_pages={(e['doc_id'],e['page']) for e in frozen_trace['evidence']})
            extra, packing = recovery.pack_recovery(q,packets,geometry+extra,prompt_builder=builder,request_check=partial(check,q))
            after_packets = list({p.id:p for p in packets+extra}.values())
            after = json.loads(source_prompt(ROOT,q,after_packets))
            check(q,json.dumps(after,ensure_ascii=False))
            receipt = {'id':identifier,'before_packet_count':len(second_prompt['original_sources']),
                'after_packet_count':len(after_packets),'before_gao_packets':[s['id'] for s in second_prompt['original_sources'] if s['doc_id']=='gao2025'],
                'after_gao_packets':[p.id for p in after_packets if p.doc_id=='gao2025'],
                'recovery_trace':trace,'geometry_trace':geometry_trace,'packing':packing,
                'request_bound_passed':True,'new_provider_calls':0,
                'model_success_measured':False,'source_verifier_unchanged':True}
            (OUT/(identifier+'_AFTER_PACKETS.json')).write_text(json.dumps([asdict(p) for p in after_packets],indent=2),encoding='utf-8')
            (OUT/(identifier+'_AFTER_PROMPT.json')).write_text(json.dumps(after,indent=2),encoding='utf-8')
            results.append(receipt)
            print(identifier, 'after gao pages', [(p.page,p.source_kind) for p in after_packets if p.doc_id=='gao2025'],flush=True)
    finally:
        close_native_store(pipeline)
    (OUT/'BEFORE_AFTER_DELIVERY.json').write_text(json.dumps(results,indent=2),encoding='utf-8')


if __name__ == '__main__':
    with zero_dispatch():
        asyncio.run(run())
