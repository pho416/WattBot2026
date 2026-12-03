"""Measure existing saved contexts; no candidate implementation or inference."""
import asyncio
import csv
import hashlib
import importlib.util
import json
from pathlib import Path
import re

from wattbot.api_budget import ModelLimit
from wattbot.common import file_hash
from wattbot.contracts import EvidencePacket, Question, SourceSpan
from wattbot.scientific import native_packets
from wattbot.scope_selection import ScopeSelector
from wattbot.source_selection import SPAN_SYSTEM, source_prompt


ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
PILOT = ROOT / 'outputs/research/round2b_paired_pilot'


def read(path):
    return json.loads(path.read_text())


def normalized(text):
    return re.sub(r'\s+', ' ', text.replace('–', '-')).casefold()


def passage_present(identifier, packets):
    for packet in packets:
        text = normalized(packet['text'])
        if identifier == 'q222' and packet['doc_id'] == 'gao2025':
            if all(needle in text for needle in ['gemma2', 'bloom', '1,247.61', '50.5', 'tco2e']):
                return True
        if identifier == 'q243' and packet['doc_id'] == 'dodge2022':
            if '6.1 billion' in text and 'parameter' in text:
                return True
        if identifier == 'q133' and packet['doc_id'] == 'griggs2024':
            if all(needle in text for needle in ['1-2 req/s', 'h100', 'underutilized', 'exorbitant']):
                return True
    return False


def as_packet(raw):
    data = dict(raw)
    data['spans'] = [SourceSpan(**span) for span in data['spans']]
    return EvidencePacket(**data)


async def main():
    allowed = {'q222', 'q243', 'q133', 'q338', 'q135', 'q213', 'q291'}
    split = read(ROOT / 'data/splits/retrieval_seed2026.json')
    locked = read(ROOT / 'outputs/research/LOCKED_DEV_EVAL_MANIFEST.json')
    assert allowed <= set(split['development']) - set(locked['question_ids'])
    assert not allowed & set(split['validation'])
    expected = {'q222': 'gao2025', 'q243': 'dodge2022', 'q133': 'griggs2024'}
    controls = read(PILOT / 'native_controls.json')
    rows = []
    for identifier, document in expected.items():
        for variant in ['historical_native_context', 'B', 'C']:
            data = controls[identifier] if variant == 'historical_native_context' else read(PILOT / 'predictions' / variant / (identifier + '.json'))
            packets = data['evidence']
            present = passage_present(identifier, packets)
            rows.append({'id': identifier, 'observation': variant,
                         'stage': 'saved_expanded_native_context' if variant == 'historical_native_context' else 'saved_final_proof_context',
                         'required_document_all_recall': int(document in {packet['doc_id'] for packet in packets}),
                         'required_passage_all_recall': int(present),
                         'required_operands_available': (2 if present else 0) if identifier == 'q222' else int(present),
                         'required_operand_count': 2 if identifier == 'q222' else 1,
                         'correct_selected_operand_count': 'NA' if variant == 'historical_native_context' else (0 if identifier == 'q222' else 1),
                         'wrong_scope_selected_fact_count': 'NA' if variant == 'historical_native_context' else (2 if identifier == 'q222' else 0),
                         'required_source_citation_all_recall': 'NA' if variant == 'historical_native_context' else int(document in json.loads(data['submission']['ref_id'])),
                         'entity_scenario_alignment_all': 'NA' if variant == 'historical_native_context' else int(identifier != 'q222'),
                         'requested_year_alignment': 'NA_NO_EXPLICIT_YEAR',
                         'observed_wrong_scope_packet_count': sum(bool(re.search(r'gemma\s+2b\s*\+\s*9b', packet['text'], re.I)) for packet in packets) if identifier == 'q222' else 'UNKNOWN_NOT_EXHAUSTIVELY_ANNOTATED',
                         'used_fact_citation_provenance_complete': 'NA' if variant == 'historical_native_context' else int(all(fact['doc_id'] in json.loads(data['submission']['ref_id']) and fact.get('page') and fact.get('source_sha256') for fact in data['facts'])),
                         'packet_count': len(packets),
                         'claim_limit': 'Exposed diagnostic; passage predicates are reviewed sufficiency checks, not general semantic entailment.'})
    locator = read(OUT / 'LOCATOR_PROBE_RESULTS.json')
    spec = importlib.util.spec_from_file_location('metrics_native_reader', ROOT / 'outputs/research/round2_repository_gap_check/check_offline.py')
    reader = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(reader)
    protocol = read(ROOT / 'outputs/submission/trial_01/protocol.json')
    store = reader.ReadOnlyNativeRecords(Path(protocol['index']) / 'native.db')
    raw_nodes = [await store.get_node(item['node_id']) for item in locator['native_raw_candidates']]
    expanded_nodes = [await store.get_node(item['node_id']) for item in locator['native_final_context']]
    def node_views(nodes):
        return [{'doc_id': node.metadata['document_id'], 'text': node.text} for node in nodes]
    for stage, nodes in [('new_raw_dense_candidates', raw_nodes), ('new_parent_expanded_retrieval', expanded_nodes)]:
        present = passage_present('q222', node_views(nodes))
        rows.append({'id': 'q222', 'observation': 'NEW_OFFLINE_entity_decomposition', 'stage': stage,
                     'required_document_all_recall': int(any(node.metadata['document_id'] == 'gao2025' for node in nodes)),
                     'required_passage_all_recall': int(present), 'required_operands_available': 2 if present else 0,
                     'required_operand_count': 2, 'correct_selected_operand_count': 'NOT_GENERATED',
                     'wrong_scope_selected_fact_count': 'NOT_GENERATED', 'required_source_citation_all_recall': 'NOT_GENERATED',
                     'entity_scenario_alignment_all': 'SOURCE_TABLE_AVAILABLE_NOT_BOUND',
                     'requested_year_alignment': 'NA_NO_EXPLICIT_YEAR',
                     'observed_wrong_scope_packet_count': 'UNKNOWN_NOT_EXHAUSTIVELY_ANNOTATED',
                     'used_fact_citation_provenance_complete': 'NOT_GENERATED',
                     'packet_count': len(nodes), 'claim_limit': 'New question-derived offline observation; not historical candidates or a new answer.'})
    extra_cases = read(OUT / 'EXPOSED_DEVELOPMENT_TRACES.json')
    references = {'q338': 'chung2025', 'q135': 'li2025b', 'q213': 'agl2025', 'q291': 'agl2025'}
    required_quotes = {'q338': 'We present the ML.ENERGY Benchmark, a benchmark suite and tool for measuring inference energy consumption under realistic service environments',
                       'q213': 'While Foxconn has since scaled back its initially proposed development',
                       'q291': 'Microsoft too is now considering reducing the scale of its initially proposed development'}
    for summary in extra_cases:
        identifier = summary['id']
        if identifier not in references:
            continue
        data = read(ROOT / summary['record_path'])
        packets = data['evidence']
        document = references[identifier]
        quoted_recall = int(any(packet['doc_id'] == document and normalized(required_quotes[identifier]) in normalized(packet['text']) for packet in packets)) if identifier in required_quotes else 'UNKNOWN_NOT_FULLY_ANNOTATED'
        citations = json.loads(data['submission']['ref_id'])
        rows.append({'id': identifier, 'observation': summary['record_path'], 'stage': 'saved_final_proof_context',
                     'required_document_all_recall': int(document in {packet['doc_id'] for packet in packets}),
                     'required_passage_all_recall': quoted_recall, 'required_operands_available': 'NA_CATEGORICAL',
                     'required_operand_count': 'NA_CATEGORICAL', 'correct_selected_operand_count': 'NA_CATEGORICAL',
                     'wrong_scope_selected_fact_count': int(identifier == 'q338'),
                     'required_source_citation_all_recall': int(document in citations),
                     'entity_scenario_alignment_all': int(identifier != 'q338'),
                     'requested_year_alignment': 'NA_NO_EXPLICIT_YEAR',
                     'observed_wrong_scope_packet_count': 'UNKNOWN_NOT_EXHAUSTIVELY_ANNOTATED',
                     'used_fact_citation_provenance_complete': int(all(fact['doc_id'] in citations and fact.get('page') and fact.get('source_sha256') for fact in data['facts'])),
                     'packet_count': len(packets),
                     'claim_limit': 'Exposed historical version; citation-set mismatch is not necessarily invalid alternate scientific support; no numerical operands required.'})
    metadata = {item['doc_id']: item for item in read(ROOT / 'data/processed/parse_manifest.json')['documents'] if item['status'] == 'ok'}
    corpus = type('ReadOnlyCorpus', (), {'documents': metadata})()
    evidence = [{'doc_id': node.metadata['document_id'], 'node_id': node.node_id,
                 'text': node.text, 'page': node.metadata.get('page'), 'metadata': node.metadata} for node in expanded_nodes]
    new_packets = native_packets({'evidence': evidence}, corpus)
    current = read(PILOT / 'predictions/B/q222.json')
    base = [as_packet(packet) for packet in current['evidence']]
    combined = list({packet.id: packet for packet in base + new_packets}.values())
    question_data = next(item for item in read(PILOT / 'inputs.json') if item['id'] == 'q222')
    question = Question.from_dict(question_data)
    existing_selector = ScopeSelector(question, {node.node_id: node for node in expanded_nodes}, base)
    target_profiles = {node.node_id: dict(existing_selector.profile(node.text),
                       roles=sorted(existing_selector.profile(node.text)['roles']))
                       for node in expanded_nodes if node.metadata['document_id'] == 'gao2025'}
    issues = current['proof_attempts'][0]['issues']
    base_prompt = source_prompt(ROOT, question, base, issues)
    combined_prompt = source_prompt(ROOT, question, combined, issues)
    limits = ModelLimit(**protocol['limits'])
    request = {'model': limits.model, 'messages': [{'role': 'system', 'content': SPAN_SYSTEM},
               {'role': 'user', 'content': combined_prompt}], 'temperature': 0,
               'max_tokens': limits.max_output_tokens, 'response_format': {'type': 'json_object'},
               'provider': {'max_price': {'request': '0'}}}
    bounded_body, reservation = limits.request(request)
    body_bytes = json.dumps(bounded_body, ensure_ascii=False).encode('utf-8')
    bound = {'reservation_dollars': str(reservation), 'body_bytes': len(body_bytes),
             'body_sha256': hashlib.sha256(body_bytes).hexdigest()}
    packing = {'kind': 'Offline assembly using existing native_packets/source_prompt/ModelLimit; not implemented candidate',
               'new_queries': locator['native_entity_decomposition_queries'],
               'raw_target_rank': 14, 'expanded_target_positions': [39, 40],
               'base_packets': len(base), 'combined_packets': len(combined),
               'extra_packets_after_existing_dedup': len(combined) - len(base),
               'base_prompt_bytes': len(base_prompt.encode()), 'combined_prompt_bytes': len(combined_prompt.encode()),
               'extra_prompt_bytes': len(combined_prompt.encode()) - len(base_prompt.encode()),
               'request_bound': bound,
               'required_passage_present': passage_present('q222', [{'doc_id': packet.doc_id, 'text': packet.text} for packet in combined]),
               'existing_C_target_profiles': target_profiles,
               'naive_first_six_would_retain_target': False, 'no_paid_calls': True,
               'remaining_gap': 'No fresh proof or bounded semantic packing result; native passage recovery alone is not answer accuracy.'}
    store.connection.close()
    with (OUT / 'EVIDENCE_STAGE_METRICS.csv').open('w', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    (OUT / 'OFFLINE_CONTEXT_BOUND.json').write_text(json.dumps(packing, indent=2, default=str) + '\n')
    print(json.dumps({'metric_rows': len(rows), 'packing': packing}, indent=2, default=str))


if __name__ == '__main__':
    asyncio.run(main())
