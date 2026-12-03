"""Audit saved replay contexts through the unchanged source verifier; no inference."""
import asyncio
import importlib.util
import json
from pathlib import Path

from wattbot.api_budget import ModelLimit
from wattbot.contracts import ContractError, EvidenceError, Question
from wattbot.corpus import Corpus
from wattbot.operand_verification import verify_operand_bindings
from wattbot.scientific import native_packets
from wattbot.source_selection import SPAN_SYSTEM, evaluate_source_bound

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[3]


def read(path):
    return json.loads(path.read_text())


def evaluate(raw, question, packets):
    try:
        proof = evaluate_source_bound(ROOT, raw, question, packets)
        if proof is None:
            return {'status': 'INSUFFICIENT', 'raw_status': raw['status']}
        return {'status': 'ACCEPT', 'submission': proof['submission'],
                'bindings': verify_operand_bindings(question, proof, packets)}
    except (ContractError, EvidenceError, KeyError) as exc:
        return {'status': 'REJECT', 'reason': str(exc)}


async def main():
    spec = importlib.util.spec_from_file_location('saved_replay', OUT.parent / 'replay.py')
    replay = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(replay)
    records, corpus = replay.store(), Corpus.load(ROOT)
    run = ROOT / 'outputs/runs/campaign_20261116_candidate_smoke_v2'
    limits = ModelLimit(**read(run / 'protocol.json')['limits'])
    results = read(OUT / 'AFTER_REPLAY.json')
    audit = {'new_paid_calls': 0, 'fresh_generation': False,
             'fresh_dense_retrieval': False, 'questions': {}}
    for qid, first, second in [('q222', 3, 4), ('q243', 7, 8), ('q133', 11, 12)]:
        question = Question.from_dict(next(q for q in read(run / 'inputs.json') if q['id'] == qid))
        prompt = (OUT / f'{qid}_replayed_prompt.json').read_text().rstrip('\n')
        packed = read(OUT / f'{qid}_replayed_prompt.json')['original_sources']
        packets = []
        for source in packed:
            if source['source_kind'] == 'original_pdf_geometry_table':
                packet = next(p for p in corpus.recover_tables(source['doc_id'], source['page'],
                    geometry_adapter=True) if p.id == source['id'])
            else:
                node = await records.get_node(source['id'].removeprefix('kohaku:'))
                packet = native_packets({'evidence': [{'doc_id': node.metadata['document_id'],
                    'node_id': node.node_id, 'page': node.metadata['page'], 'text': node.text,
                    'metadata': node.metadata}]}, corpus)[0]
            assert packet.text == ''.join(line['text'] for line in source['lines'])
            assert (packet.id, packet.doc_id, packet.page) == (source['id'], source['doc_id'], source['page'])
            packets.append(packet)
        body, _ = limits.request({'model': limits.model, 'messages': [
            {'role': 'system', 'content': SPAN_SYSTEM}, {'role': 'user', 'content': prompt}],
            'temperature': 0, 'max_tokens': limits.max_output_tokens,
            'response_format': {'type': 'json_object'}, 'provider': {'max_price': {'request': '0'}}})
        request_bytes = len(json.dumps(body, ensure_ascii=False).encode('utf-8'))
        historical = read(ROOT / f'outputs/research/round2e2_paid_pilot/predictions/CANDIDATE/{qid}.json')
        raw_proof = historical['proof_attempts'][-1]['raw_proof']
        frozen_raw = json.loads(read(replay.LEDGER / f'response-{second:04d}.json')['choices'][0]['message']['content'])
        initial, _ = await replay.sources(first, records, corpus)
        original_final, _ = await replay.sources(second, records, corpus)
        receipt = results[qid]['replay_trace']['table_geometry_adapter']
        value = {'all_final_sources_authenticated': True, 'packet_count': len(packets),
            'prompt_utf8_bytes': len(prompt.encode('utf-8')), 'request_utf8_bytes': request_bytes,
            'request_contract_passed': True, 'geometry_pages': receipt['eligible_pages'],
            'geometry_ids': receipt['selected_ids'], 'recovery_packets': receipt['total_recovery_packets'],
            'new_prompt_bytes': receipt['total_new_prompt_bytes'],
            'historical_proof_on_repaired_context': evaluate(raw_proof, question, packets),
            'frozen_smoke_proof_on_repaired_context': evaluate(frozen_raw, question, packets),
            'historical_proof_on_original_smoke_context': evaluate(raw_proof, question, original_final)}
        if qid == 'q222':
            value['without_geometry'] = evaluate(raw_proof, question,
                [p for p in packets if p.source_kind != 'original_pdf_geometry_table'])
            assert value['without_geometry']['status'] == 'REJECT'
            bindings = value['historical_proof_on_repaired_context']['bindings']
            assert bindings['status'] == 'source_constraints_checked'
            cells = {b['role']['entity']: b for b in bindings['bindings']}
            assert all(any(identity['text'].strip() == entity
                           for identity in binding['column_binding']['row_identities'])
                       for entity, binding in cells.items())
            assert cells['BLOOM']['value'] == '50.5' and cells['Gemma2']['value'] == '1247.61'
            assert cells['BLOOM']['column_binding']['column'] == cells['Gemma2']['column_binding']['column'] == 5
            assert cells['BLOOM']['linked_footnotes'][0]['marker'] == 'a'
            assert all(b['unit'] == 'tCO2e' and not b['fidelity_issues'] for b in cells.values())
        if qid == 'q243':
            target = 'kohaku:dodge2022:sec7:p7'
            target_packet = next(p for p in packets if p.id == target)
            assert 'over 6.1 billion parameters' in target_packet.text
            doc_order = list(dict.fromkeys(p.doc_id for p in original_final))
            value['evidence_stages'] = {
                'target_present_in_initial_selected_context': target in {p.id for p in initial},
                'target_present_in_original_final_context': target in {p.id for p in original_final},
                'target_present_in_recorded_native_recovery': target in results[qid]['replay_trace']['evidence_ids'],
                'target_present_in_repaired_hierarchy_complement': target in results[qid]['replay_trace']['question_page_recovery']['selected_ids'],
                'target_present_in_repaired_final_context': target in {p.id for p in packets},
                'retrieved_document_rank': doc_order.index('dodge2022') + 1,
                'original_hierarchy_eligible_documents': results[qid]['original_eligible_documents'],
                'first_observed_absence': 'Initial native selected-context boundary; earlier dense/ranking candidates were not saved.',
                'demonstrated_recovery_loss': 'Eight-document insertion-order cutoff excluded an already retrieved document ranked twelfth.'}
        assert value['historical_proof_on_repaired_context']['status'] == 'ACCEPT'
        assert value['recovery_packets'] <= 6 and value['new_prompt_bytes'] <= 32768
        assert len(value['geometry_pages']) <= 2
        audit['questions'][qid] = value
    records.connection.close()
    (OUT / 'BINDING_AND_LIMIT_AUDIT.json').write_text(json.dumps(audit, indent=2) + '\n')
    print(json.dumps({qid: {k: v for k, v in value.items() if 'proof' not in k}
                      for qid, value in audit['questions'].items()}, indent=2))


if __name__ == '__main__':
    asyncio.run(main())
