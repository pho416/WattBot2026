"""Offline saved-proof parity and on-demand real-corpus table extraction."""
from dataclasses import asdict
from datetime import datetime, timezone
import importlib.util
import json
from pathlib import Path
import socket
import sys
import tempfile
import time
import zipfile
from decimal import Decimal

ROOT = Path(__file__).resolve().parents[3]
OUTPUT = Path(__file__).parent
sys.path.insert(0, str(ROOT))

from wattbot.common import file_hash, workspace_path
from wattbot.api_budget import ModelLimit
from wattbot.contracts import ContractError, EvidenceError, Question
from wattbot.corpus import Corpus
from wattbot.scientific import SYSTEM, evaluate_proof, native_packets, proof_prompt


def save(name, value):
    with (OUTPUT / name).open('x', encoding='utf-8') as stream:
        json.dump(value, stream, indent=2, ensure_ascii=False)


def no_network(*args, **kwargs):
    raise RuntimeError('Network disabled for this offline source probe')


def replay(evaluate, original, question, native, packets):
    errors = []
    for attempt in original['proof_attempts']:
        try:
            proof = evaluate(attempt['raw_proof'], question, packets)
        except (ContractError, EvidenceError, KeyError, ValueError, TypeError, AttributeError) as error:
            errors.append(str(error))
            continue
        if proof is not None:
            return proof['submission'], errors, True
    return native['submission'], errors, False


def run():
    if any((OUTPUT / name).exists() for name in ('step7_saved_proof_parity.json', 'step7_native_table_probe.json')):
        raise RuntimeError('Refusing to replace completed probe receipts')
    socket.socket.connect = no_network
    socket.create_connection = no_network
    corpus = Corpus.load(ROOT)
    source = ROOT / 'outputs/research/backbone_duel_20261114/answer_head'
    questions = [Question.from_dict(raw) for raw in json.loads((source / 'inputs.json').read_text())]
    frozen = json.loads((source / 'prediction_freeze.json').read_text())['predictions']
    selected_pages = {}
    model_metadata = json.loads((OUTPUT / 'openrouter_metadata_check.json').read_text())
    protocol = json.loads((source.parent / 'answer_contract/protocol.json').read_text())
    limits = ModelLimit(**dict(protocol['limits'], input_per_million=model_metadata['input_per_million'],
                               output_per_million=model_metadata['output_per_million']))
    prompt_costs = []
    records = []
    with tempfile.TemporaryDirectory(prefix='wattbot-proof-parity-') as temporary:
        baseline_file = Path(temporary) / 'scientific.py'
        with zipfile.ZipFile(OUTPUT / 'source_before_step7.zip') as archive:
            baseline_file.write_bytes(archive.read('wattbot/scientific.py'))
        specification = importlib.util.spec_from_file_location('wattbot._offline_baseline_scientific', baseline_file)
        baseline = importlib.util.module_from_spec(specification)
        specification.loader.exec_module(baseline)
        for question in questions:
            checkpoint = source / 'questions' / (question.id + '.json')
            if file_hash(checkpoint) != frozen[question.id]:
                raise RuntimeError('Saved paid proof checkpoint changed')
            original = json.loads(checkpoint.read_text())
            native_path = workspace_path(ROOT, original['native_control_path'])
            if file_hash(native_path) != original['native_control_sha256']:
                raise RuntimeError('Saved native control changed')
            native = json.loads(native_path.read_text())
            packets = native_packets(native, corpus)
            body,reservation = limits.request({'model':limits.model,'messages':[
                {'role':'system','content':SYSTEM},{'role':'user','content':proof_prompt(question,packets)}]})
            prompt_costs.append({'id':question.id,'body_bytes':len(json.dumps(body,ensure_ascii=False).encode('utf-8')),
                                 'first_request_reservation_dollars':str(reservation)})
            before, before_errors, before_verified = replay(baseline.evaluate_proof, original, question, native, packets)
            after, after_errors, after_verified = replay(evaluate_proof, original, question, native, packets)
            records.append({'id': question.id, 'submission_unchanged': before == after,
                            'before_verified': before_verified, 'after_verified': after_verified,
                            'before_errors': before_errors, 'after_errors': after_errors,
                            'saved_proof_sha256': frozen[question.id]})
            for packet in packets:
                key = (packet.doc_id, packet.page)
                if packet.page and any(chunk['content_type'] == 'table' for chunk in corpus.pages.get(key, [])):
                    selected_pages.setdefault(key, question.id)
    save('step7_saved_proof_parity.json', {'checked_at': datetime.now(timezone.utc).isoformat(),
         'questions': len(records), 'all_submissions_unchanged': all(record['submission_unchanged'] for record in records),
         'records': records, 'new_inference': False, 'gold_answers_read': False, 'paid_calls': 0,
         'interpretation': 'Saved response parity only; not a new official-scored evaluation or table ablation'})
    if not all(record['submission_unchanged'] for record in records):
        raise RuntimeError('Saved-response change requires investigation before acceptance')
    operational_remaining = Decimal(protocol['budget_before']['remaining_working_dollars'])
    maximum_calls = protocol['maximum_physical_calls']
    def worst_quota(byte_cap):
        return ((Decimal(byte_cap+8192)*Decimal(limits.input_per_million)+
                 Decimal(limits.max_output_tokens)*Decimal(limits.output_per_million))/1_000_000)*maximum_calls
    proposed_cap = 100000
    save('answer_contract_linux_preflight.json', {
        'current_pricing_receipt_sha256':file_hash(OUTPUT/'openrouter_metadata_check.json'),
        'original_protocol_sha256':file_hash(source.parent/'answer_contract/protocol.json'),
        'original_protocol_not_modified':True,'current_rates':asdict(limits),
        'maximum_physical_calls':maximum_calls,'historical_byte_cap_current_worst_quota':str(worst_quota(limits.max_request_bytes)),
        'remaining_working_dollars':str(operational_remaining),'proposed_byte_cap':proposed_cap,
        'proposed_current_worst_quota':str(worst_quota(proposed_cap)),
        'all_first_request_bodies_fit_proposal':all(row['body_bytes']<=proposed_cap for row in prompt_costs),
        'proposal_fits_working_allowance':worst_quota(proposed_cap)<=operational_remaining,
        'prompt_costs':prompt_costs,'paid_execution_authorized':False,'paid_calls':0,
        'note':'A tighter hard byte cap could make the original 52-call ablation affordable. Amend and freeze authorization before dispatch; oversize requests must fail, never truncate silently. Windows single-writer and provider/source fidelity gates remain blocking.'})
    page_records = []
    for (doc_id, page), question_id in list(selected_pages.items())[:4]:
        pdf = corpus.papers / (doc_id + '.pdf')
        original_hash = file_hash(pdf)
        started = time.perf_counter()
        try:
            packets = corpus.recover_tables(doc_id, page)
            result = {'status': 'extracted' if packets else 'no_native_table_detected',
                      'packets': [asdict(packet) for packet in packets], 'tables': len(packets)}
        except (ContractError, EvidenceError) as error:
            result = {'status': 'source_fidelity_blocked', 'error': str(error), 'tables': 0}
        if file_hash(pdf) != original_hash:
            raise RuntimeError('Source PDF changed during table extraction')
        page_records.append({'doc_id': doc_id, 'page': page, 'native_question_checkpoint': question_id,
                             'source_sha256': original_hash, 'elapsed_seconds': time.perf_counter() - started,
                             **result})
        print(json.dumps({key: value for key, value in page_records[-1].items() if key != 'packets'}), flush=True)
    save('step7_native_table_probe.json', {'checked_at': datetime.now(timezone.utc).isoformat(),
         'pages': page_records, 'page_selection': 'First four unique saved-native pages with existing parsed table blocks; no labels or new retrieval',
         'paid_calls': 0, 'gpu_allocation': False, 'indexes_rebuilt': 0,
         'accuracy_measured': False, 'scope': 'On-demand native cell geometry and original source identity, not precise figure reading'})
    print(json.dumps({'saved_submissions_unchanged': len(records), 'table_pages_probed': len(page_records),
                      'tables_detected': sum(record['tables'] for record in page_records)}), flush=True)


if __name__ == '__main__':
    run()
