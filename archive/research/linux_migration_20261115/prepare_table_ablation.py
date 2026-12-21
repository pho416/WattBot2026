"""Offline original-PDF table augmentation on the same 26 frozen native retrievals."""
from dataclasses import asdict, replace
from pathlib import Path

from wattbot.api_budget import ModelLimit
from wattbot.common import file_hash
from wattbot.corpus import Corpus
from wattbot.scientific import native_packets, proof_prompt
from wattbot.scientific_run import controls, frozen_system
from wattbot.storage import save

root = Path(__file__).resolve().parents[3]
migration = Path(__file__).resolve().parent
source = root / 'outputs/research/backbone_duel_20261114/answer_contract/linux_full_prompt'
protocol, questions, records, _ = controls(root, source)
corpus = Corpus.load(root)
output = migration / 'pdf_table_ablation'
output.mkdir(exist_ok=True)
(output / 'packets').mkdir(exist_ok=True)
limits = replace(ModelLimit(**protocol['limits']), max_request_bytes=400000)
system = frozen_system(source)
summary = {}
for question in questions:
    target = output / 'packets' / (question.id + '.json')
    packets = native_packets(records[question.id], corpus, pdf_tables=True)
    save(target, [asdict(packet) for packet in packets])
    kwargs = {'model': limits.model, 'messages': [{'role': 'system', 'content': system},
        {'role': 'user', 'content': proof_prompt(question, packets)}], 'temperature': 0,
        'max_tokens': 8192, 'response_format': {'type': 'json_object'},
        'provider': {'max_price': {'request': '0'}}}
    body, reserve = limits.request(kwargs)
    import json
    summary[question.id] = {'packets_sha256': file_hash(target), 'packets': len(packets),
        'new_pdf_tables': sum(packet.source_kind == 'original_pdf_native_table' for packet in packets),
        'first_request_bytes': len(json.dumps(body, ensure_ascii=False).encode('utf-8')),
        'first_reservation_dollars': str(reserve)}
    print(question.id, summary[question.id]['new_pdf_tables'], 'tables', flush=True)
save(output / 'offline_preflight.json', {'question_ids': protocol['question_ids'], 'questions': summary,
    'source_protocol_sha256': file_hash(source / 'protocol.json'), 'limits': asdict(limits),
    'new_paid_calls': 0, 'mechanism': 'Original retrieved PDF pages only; native cell grid, original textbox content, repeated-header label groups and exact unit/coordinate binding. No gold-guided page choice or chart estimation.',
    'next_gate': 'Authorize a separate controlled answer-head ablation after the production worker stops; no concurrent paid run.'})
