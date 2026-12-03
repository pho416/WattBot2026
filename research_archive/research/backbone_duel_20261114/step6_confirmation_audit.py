"""Post-prediction provenance audit; no labels, scoring or model calls."""
import json
import os
from pathlib import Path
import sys

ROOT=Path('E:/WattBot2026');sys.path.insert(0,str(ROOT))
os.environ['LITELLM_LOCAL_MODEL_COST_MAP']='True'
from wattbot.common import file_hash,reference_ids
from wattbot.corpus import Corpus
from wattbot.paperqa_sources import PaperQASource
from wattbot.storage import save
OUT=ROOT/'outputs/research/backbone_duel_20261114';RUN=OUT/'confirmation'


def audit():
    assert json.loads((RUN/'completion.json').read_text())['three_way_complete']
    protocol=json.loads((RUN/'protocol.json').read_text())
    freeze=json.loads((RUN/'prediction_freeze.json').read_text())
    questions={q['id']:q for q in json.loads((RUN/'inputs.json').read_text())}
    from paperqa.types import Text
    from kohakuvault import KVault
    corpus=Corpus.load(ROOT)
    vault=KVault(str(OUT/'kohaku_index/native.db'),table='rag_nodes_kv')
    checked=[]
    for candidate in protocol['candidates']:
        assert all(file_hash(RUN/p)==h for p,h in freeze['predictions'][candidate].items())
        for qid in protocol['question_ids']:
            record=json.loads((RUN/'live'/candidate/'questions'/(qid+'.json')).read_text())
            assert record['status'] in {'answer','abstain'} and record['mock_inference'] is False
            assert record['submission']['answer_unit']==questions[qid]['answer_unit']
            refs=set(reference_ids(record['submission']['ref_id']))
            if candidate=='paperqa_source_native':
                session=record['native_session'];by_id={}
                for context in session['contexts']:
                    source=PaperQASource.from_upstream(Text.model_validate(context['text']))
                    assert source==PaperQASource.from_packet(corpus.packet(source.name))
                    by_id[context['id']]=source
                assert not refs or refs=={by_id[c].doc_id for c in session['used_contexts']}
                assert record['native_state_history'], 'Complete search-state provenance not retained'
                amount=len(session['contexts'])
            elif candidate=='kohaku_source_native':
                for evidence in record['evidence']:
                    native=vault[evidence['node_id']]
                    assert native['text']==evidence['text'] and native['metadata']==evidence['metadata']
                    assert corpus.documents[evidence['doc_id']]['source_sha256']==vault[evidence['doc_id']]['metadata']['source_sha256']
                assert refs<={e['doc_id'] for e in record['evidence']}
                amount=len(record['evidence'])
            else:
                for evidence in record['evidence']:
                    assert evidence['source_sha256']==corpus.documents[evidence['doc_id']]['source_sha256']
                assert refs<={e['doc_id'] for e in record['evidence']}
                amount=len(record['evidence'])
            checked.append({'id':qid,'candidate':candidate,'source_records_checked':amount,
                'source_identity_text_numbers_units_and_citation_binding':'passed',
                'limitation':'This is source preservation, not an assertion that generated claims or calculations are entailed.'})
    before=json.loads((RUN/'run_configuration.json').read_text())['historical_native_checkpoints']
    assert all(file_hash(OUT/'kohaku_index/documents'/(q+'.json'))==h for q,h in before.items())
    old=json.loads((OUT/'prediction_freeze.json').read_text())
    assert all(file_hash(OUT/p)==h for hashes in old['predictions'].values() for p,h in hashes.items())
    assert file_hash(ROOT/'Score.py')==protocol['scorer_sha256']
    save(RUN/'source_fidelity.json',{'passed':True,'predictions_checked':54,'records':checked,
        'historical_24_predictions_unchanged':True,'native_122_document_checkpoints_unchanged':True,
        'official_scorer_unchanged':True,'paid_calls':0,'labels_read':False})
    print('CONFIRMATION_SOURCE_FIDELITY_PASSED',len(checked))


if __name__=='__main__':audit()
