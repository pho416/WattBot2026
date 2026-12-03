"""Unlabeled fixed-trajectory impact and cost projection; no model calls."""
import asyncio
import csv
from decimal import Decimal, ROUND_CEILING
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

from wattbot.contracts import EvidencePacket, Question, SourceSpan
from wattbot.kohaku_recovery import recover_question_pages
from wattbot.source_selection import source_prompt
from wattbot.scientific_run import read
from wattbot.common import file_hash
from wattbot.storage import save

ROOT=Path(__file__).resolve().parents[3]
OUT=Path(__file__).resolve().parent


def main():
    spec=importlib.util.spec_from_file_location('impact_native_reader',ROOT/'outputs/research/round2_repository_gap_check/check_offline.py')
    probe=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(probe)
    protocol=read(ROOT/'outputs/submission/trial_01/protocol.json')
    store=probe.ReadOnlyNativeRecords(Path(protocol['index'])/'native.db')
    before=file_hash(Path(protocol['index'])/'native.db')
    docs={item['doc_id']:item for item in read(ROOT/'data/processed/parse_manifest.json')['documents'] if item['status']=='ok'}
    corpus=SimpleNamespace(documents=docs)
    with (ROOT/'data/raw/test_Q.csv').open(encoding='utf-8-sig',newline='') as stream:
        questions=[Question.from_dict({key:row[key] for key in ['id','question','answer_unit']}) for row in csv.DictReader(stream)]
    rows=[]
    for question in questions:
        record=read(ROOT/'outputs/submission/trial_01/questions'/f'{question.id}.json')
        attempts=record.get('proof_attempts',[])
        result={'id':question.id,'category':'unknown','reason':'missing source/proof trajectory',
            'new_packet_ids':'[]','basis':'frozen historical native/proof trajectory; future fresh LLM variability excluded'}
        if len(attempts)==1 and record.get('status')=='answer' and record.get('facts'):
            result.update(category='definitely_unchanged',reason='Accepted first proof; recovery callback not invoked')
        elif len(attempts)>=2 and isinstance(attempts[0].get('raw_proof'),dict) and attempts[1].get('evidence_ids'):
            try:
                by_id={item['id']:item for item in record.get('evidence',[]) if 'source_kind' in item}
                packets=[]
                for identifier in attempts[1]['evidence_ids']:
                    item=dict(by_id[identifier])
                    item['spans']=[SourceSpan(**span) for span in item['spans']]
                    packets.append(EvidencePacket(**item))
                if any(packet.source_sha256!=docs[packet.doc_id]['source_sha256'] for packet in packets):
                    raise ValueError('Source identity mismatch')
                extra,trace=asyncio.run(recover_question_pages(SimpleNamespace(store=store),question,corpus,
                    attempts[0]['raw_proof'],packets,scope_operand_selection=True,
                    prompt_builder=lambda question,packets:source_prompt(ROOT,question,packets)))
                result.update(category='changed' if extra else 'definitely_unchanged',
                    reason='Original second-proof source pool reconstructed; C adds original packets' if extra else 'Reconstructed source pool; C adds no packets',
                    new_packet_ids=json.dumps([packet.id for packet in extra]))
            except Exception as error:
                result['reason']='Cannot reconstruct/validate frozen recovery pool: '+type(error).__name__
        rows.append(result)
    store.connection.close()
    if before!=file_hash(Path(protocol['index'])/'native.db'):
        raise ValueError('Original native index changed')
    with (OUT/'TEST_IMPACT.csv').open('x',newline='') as stream:
        writer=csv.DictWriter(stream,list(rows[0]));writer.writeheader();writer.writerows(rows)
    counts={category:sum(row['category']==category for row in rows) for category in ['changed','definitely_unchanged','unknown']}
    changed={row['id'] for row in rows if row['category']=='changed'}
    ledger=read(ROOT/'outputs/research/backbone_api_budget/allocations/submission_trial_01/global_budget.json')
    historical=ledger['entries']
    native=[entry for entry in historical if entry['status']=='completed' and 'native' in entry['candidate']]
    proof=[entry for entry in historical if entry['status']=='completed' and 'scientific' in entry['candidate']]
    def quoted(entries):
        return sum((Decimal(str(entry.get('usage',{}).get('prompt_tokens',0)))*Decimal('.038')+
            Decimal(str(entry.get('usage',{}).get('completion_tokens',0)))*Decimal('.500') for entry in entries),Decimal(0))/Decimal(1000000)
    mean_native=quoted(native)/len(native) if native else Decimal(0)
    mean_proof=quoted(proof)/len(proof) if proof else Decimal(0)
    def forecast(count,reuse_native=False):
        calls_per_question=2 if reuse_native else 4
        physical=int((Decimal(count*calls_per_question)*Decimal('1.25')).to_integral_value(rounding=ROUND_CEILING))
        typical=count*((Decimal(0) if reuse_native else 2*mean_native)+2*mean_proof)
        return {'questions':count,'reuse_native_controls':reuse_native,'typical_at_historical_token_means':str(typical),
            'projection_with_15pct_token_variability_25pct_retry_10pct_reserve':str(typical*Decimal('1.15')*Decimal('1.25')*Decimal('1.10')),
            'max_physical_requests_with_25pct_retry':physical,
            'strict_serialized_request_exposure_bound':str(Decimal(physical)*Decimal('.023865')),
            'not_authorized':True}
    save(OUT/'TEST_IMPACT_SUMMARY.json',{'counts':counts,'total':len(rows),
        'qualification':'Evidence impact conditional on exact preserved native/proof trajectory. Not a forecast of changed answers or independent fresh-native randomness.',
        'unknowns_not_treated_as_unchanged':True,'source_index_preserved':True,
        'mean_uncached_native_cost_at_caps':str(mean_native),'mean_uncached_proof_cost_at_caps':str(mean_proof),
        'selective_new_native_and_proof':forecast(len(changed)),'selective_cached_native_proof_only':forecast(len(changed),True),
        'selective_including_unknown_upper_candidate_count':forecast(len(changed)+counts['unknown']),
        'full_317':forecast(317)})
    print(json.dumps({'counts':counts,'changed':len(changed),'mean_native':str(mean_native),'mean_proof':str(mean_proof)},indent=2))


if __name__=='__main__':main()
