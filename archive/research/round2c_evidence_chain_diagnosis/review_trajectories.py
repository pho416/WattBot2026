"""Exposed development trace checks and unlabeled impact risk review."""
import asyncio
import csv
import importlib.util
import json
from pathlib import Path

from wattbot.api_budget import ModelLimit
from wattbot.contracts import EvidencePacket, Question, SourceSpan
from wattbot.common import file_hash
from wattbot.scientific_run import read
from wattbot.source_selection import SPAN_SYSTEM, source_prompt
from wattbot.storage import save

ROOT=Path(__file__).resolve().parents[3]
OUT=Path(__file__).resolve().parent


def main():
    ids={'q222','q338','q135','q213','q291'}
    split=read(ROOT/'data/splits/retrieval_seed2026.json');lock=read(ROOT/'outputs/research/LOCKED_DEV_EVAL_MANIFEST.json')
    assert ids<=set(split['development'])-set(lock['question_ids']) and not ids&set(split['validation'])
    development=[];seen=set()
    with (ROOT/'outputs/research/post_submission_0843_audit/DEVELOPMENT_FAILURES.csv').open() as stream:
        for row in csv.DictReader(stream):
            if row['id'] not in ids or row['id'] in seen:continue
            seen.add(row['id']);record=read(ROOT/row['record_path'])
            native_docs=sorted({item['doc_id'] for item in record.get('native_evidence',[])})
            final_docs=sorted({item['doc_id'] for item in record.get('evidence',[])})
            development.append({'id':row['id'],'record_path':row['record_path'],
                'record_schema':list(record),'native_selected_documents':native_docs or 'UNKNOWN_NOT_DIRECTLY_SAVED',
                'final_packet_documents':final_docs,'native_doc_recall_from_prior_audit':row['native_gold_document_recall'],
                'historical_prediction':row['predicted_value'],'gold_value':row['gold_value'],
                'failure':row['failure'],'proof_facts':record.get('facts',[]),
                'proof_issues':[item.get('issues',[]) for item in record.get('proof_attempts',[])]})
    save(OUT/'EXPOSED_DEVELOPMENT_TRACES.json',development)
    spec=importlib.util.spec_from_file_location('review_native_reader',ROOT/'outputs/research/round2_repository_gap_check/check_offline.py')
    probe=importlib.util.module_from_spec(spec);spec.loader.exec_module(probe)
    protocol=read(ROOT/'outputs/submission/trial_01/protocol.json')
    store=probe.ReadOnlyNativeRecords(Path(protocol['index'])/'native.db')
    docs={item['doc_id']:item for item in read(ROOT/'data/processed/parse_manifest.json')['documents'] if item['status']=='ok'}
    corpus=type('SourceCorpus',(),{'documents':docs})()
    with (ROOT/'data/raw/test_Q.csv').open(encoding='utf-8-sig',newline='') as stream:
        questions={row['id']:Question.from_dict({key:row[key] for key in ['id','question','answer_unit']}) for row in csv.DictReader(stream)}
    with (ROOT/'outputs/research/round2b_paired_pilot/TEST_IMPACT.csv').open() as stream:impacts=list(csv.DictReader(stream))
    risk_rows=[];unknown=[]
    for row in impacts:
        if row['category']=='unknown':
            record=read(ROOT/'outputs/submission/trial_01/questions'/f'{row["id"]}.json')
            attempts=record.get('proof_attempts',[])
            resolved=(len(attempts)==1 and attempts[0]['raw_proof'].get('status')=='answer' and
                record.get('verification')=='native_categorical_scope_fallback' and
                bool(record.get('categorical_scope_guard',{}).get('rejected_scientific_facts')))
            unknown.append({'id':row['id'],'resolved_category':'definitely_unchanged_under_frozen_trajectory' if resolved else 'unknown',
                'reason':'Accepted first scientific proof then categorical guard erased facts; no recovery callback' if resolved else 'Incomplete trajectory',
                'hidden_answer_correctness':'UNKNOWN'})
        if row['category']!='changed':continue
        question=questions[row['id']]
        record=read(ROOT/'outputs/submission/trial_01/questions'/f'{question.id}.json')
        by_id={item['id']:item for item in record['evidence']}
        base=[]
        for identifier in record['proof_attempts'][1]['evidence_ids']:
            item=dict(by_id[identifier]);item['spans']=[SourceSpan(**span) for span in item['spans']]
            base.append(EvidencePacket(**item))
        extra=[]
        for identifier in json.loads(row['new_packet_ids']):
            node=asyncio.run(store.get_node(identifier.removeprefix('kohaku:')))
            sha=docs[node.metadata['document_id']]['source_sha256']
            if node.metadata.get('source_sha256') not in (None,sha):raise ValueError('New packet PDF changed')
            extra.append(EvidencePacket(identifier,node.metadata['document_id'],node.node_id,node.metadata['page'],sha,node.text,
                [SourceSpan(0,len(node.text),node.text)],source_kind='native_kohaku_context'))
        body_fits=True
        try:
            ModelLimit(**protocol['limits']).request({'model':protocol['limits']['model'],
                'messages':[{'role':'system','content':SPAN_SYSTEM},{'role':'user','content':source_prompt(ROOT,question,base+extra)}],
                'max_tokens':protocol['limits']['max_output_tokens']})
        except ValueError:body_fits=False
        risk_rows.append({'id':question.id,'question':question.question,'new_packets':len(extra),
            'source_provenance_valid':True,'original_packets_removed':0,'complete_request_fits':body_fits,
            'source_views':[{'id':packet.id,'doc_id':packet.doc_id,'page':packet.page,
                'original_text':packet.text,'has_question_number':any(token in packet.text for token in question.question.split() if any(char.isdigit() for char in token))}
                for packet in extra], 'status':'UNLABELED_RISK_REVIEW_NOT_CONFIRMED_IMPROVEMENT'})
    store.connection.close()
    save(OUT/'TEST_CHANGED_SOURCE_REVIEW.json',risk_rows)
    save(OUT/'UNKNOWN_RESOLUTION.json',unknown)
    print('Exposed development',[(row['id'],row['native_selected_documents'],row['final_packet_documents']) for row in development])
    print('Unknown resolution',unknown)
    print('Changed review',len(risk_rows),'budget fits',sum(row['complete_request_fits'] for row in risk_rows))


if __name__=='__main__':main()
