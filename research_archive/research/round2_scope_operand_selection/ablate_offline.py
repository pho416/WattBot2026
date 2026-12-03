"""Identical-pool evidence-only ablation, never inference or protected labels."""
import asyncio
import argparse
import csv
import importlib.util
import json
from pathlib import Path
import time
from types import SimpleNamespace

from wattbot.contracts import Question, EvidencePacket, SourceSpan
from wattbot.kohaku_recovery import recover_question_pages
from wattbot.scientific import native_packets
from wattbot.source_selection import source_prompt

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent


def main():
    global OUT
    parser = argparse.ArgumentParser()
    parser.add_argument('--output-dir', type=Path, default=OUT)
    arguments = parser.parse_args()
    OUT = arguments.output_dir.resolve()
    OUT.mkdir(parents=True, exist_ok=True)
    path = ROOT / 'outputs/research/round2_repository_gap_check/check_offline.py'
    spec = importlib.util.spec_from_file_location('preserved_scope_probe', path)
    probe = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(probe)
    probe.OUT = OUT
    probe.main()
    checks = json.loads((OUT / 'OFFLINE_RESULTS.json').read_text())
    documents = {item['doc_id']: item for item in probe.read(ROOT / 'data/processed/parse_manifest.json')['documents']
                 if item['status'] == 'ok'}
    corpus = SimpleNamespace(documents=documents)
    protocol = probe.read(ROOT / 'outputs/submission/trial_01/protocol.json')
    store = probe.ReadOnlyNativeRecords(Path(protocol['index']) / 'native.db')
    rows, receipts = [], []
    folders = {'q243': 'production_serialized_development', 'q222': 'production_development',
               'q133': 'source_native_integration/scope_ablation'}
    targets = {'q243': ('dodge2022', '6.1'), 'q222': ('gao2025', '1,247.61'), 'q133': ('griggs2024', '1-2 req/s')}
    for identifier, relative in folders.items():
        folder = ROOT / 'outputs/research/linux_migration_20261115' / relative
        question = Question.from_dict(next(item for item in probe.read(folder / 'inputs.json') if item['id'] == identifier))
        record = probe.read(folder / 'questions' / f'{identifier}.json')
        if 'native_evidence' in record:
            packets = native_packets({'evidence': record['native_evidence']}, corpus)
        else:
            packets = [EvidencePacket(item['id'], item['doc_id'], item['chunk_id'], item['page'],
                item['source_sha256'], item['text'], [SourceSpan(0, len(item['text']), item['text'])],
                source_kind=item['source_kind'], table=item.get('table'))
                for item in record['evidence'] if item['source_kind'] == 'native_kohaku_context']
        raw = record['proof_attempts'][0]['raw_proof']
        observed_pool = None
        for arm in ['A', 'B', 'C']:
            start = time.perf_counter()
            extra, trace = ([], {}) if arm == 'A' else asyncio.run(recover_question_pages(
                SimpleNamespace(store=store), question, corpus, raw, packets,
                prompt_builder=lambda question, packets: source_prompt(ROOT, question, packets),
                scope_operand_selection=arm == 'C'))
            pool = [item['node_id'] for item in trace.get('candidate_scores', [])]
            if arm == 'B':
                observed_pool = pool
            if arm == 'C':
                assert observed_pool == pool
            doc_id, marker = targets[identifier]
            combined = packets + extra
            selector_trace = trace.get('scope_operand_selection', {})
            rows.append({'case': identifier, 'arm': arm, 'kind': 'exposed_diagnostic_not_independent_validation',
                'same_B_C_pool': True, 'initial_packets': len(packets), 'added_packets': len(extra),
                'final_packets': len(combined), 'target_marker_present': any(source.doc_id == doc_id and marker in source.text for source in combined),
                'target_marker_new': any(source.doc_id == doc_id and marker in source.text for source in extra),
                'wrong_entity_added': 'not_independently_labelled',
                'unresolved_structural_roles': len(selector_trace.get('unresolved_roles', [])) if arm == 'C' else 'not_measured',
                'source_doc_coverage': json.dumps(sorted({source.doc_id for source in combined})),
                'prompt_utf8_bytes': len(source_prompt(ROOT, question, combined).encode()),
                'actual_context_tokens': 'not_measured', 'probe_seconds': time.perf_counter() - start,
                'api_cost_dollars': '0', 'answer_correctness': 'not_measured'})
            receipts.append({'id': identifier, 'arm': arm, 'trace': trace,
                'new_sources': [{'id': source.id, 'doc_id': source.doc_id, 'page': source.page, 'text': source.text} for source in extra]})
    store.connection.close()
    import sys
    sys.path.insert(0, str(ROOT / 'tests'))
    from test_question_page_recovery import fixture_store
    from test_scientific import packet
    fixtures = [
        ('entity_saturation', Question('fixture', 'How much energy did Cedar use in 2022?', 'kWh'),
         {**{f'wrong{index}': f'Other energy models did use much energy in 2022: {index} kWh.' for index in range(7)},
          'target': 'Cedar consumed 4 kWh during 2022.'}, {'target'}),
        ('two_operands', Question('fixture', 'Compare Cedar training energy in 2021 versus Birch training energy in 2022.', 'kWh'),
         {'a': 'Cedar training used 4 kWh in 2021.', 'b': 'Birch training used 2 kWh in 2022.',
          'wrong': 'Birch training used 9 kWh in 2021.'}, {'a','b'}),
        ('rate_scope', Question('fixture', 'Which accelerator is underutilized at 1-2 per second?', 'is_blank'),
         {'wrong': 'At 3-4 req/s A100 is underutilized.', 'target': 'At 1-2 req/s H100 is underutilized.'}, {'target'}),
    ]
    for name, question, texts, required in fixtures:
        pipeline, synthetic_corpus, nodes, reads = fixture_store(texts)
        base = [packet('Earlier source context.')]
        observed_pool = None
        for arm in ['A','B','C']:
            start = time.perf_counter()
            extra, trace = ([], {}) if arm == 'A' else asyncio.run(recover_question_pages(
                pipeline, question, synthetic_corpus, {}, base, scope_operand_selection=arm == 'C'))
            pool = [item['node_id'] for item in trace.get('candidate_scores', [])]
            if arm == 'B': observed_pool = pool
            if arm == 'C': assert pool == observed_pool
            selected = {source.chunk_id for source in extra}
            rows.append({'case': name, 'arm': arm, 'kind': 'synthetic_no_production_retrieval_or_accuracy',
                'same_B_C_pool': True, 'initial_packets': len(base), 'added_packets': len(extra),
                'final_packets': len(base)+len(extra), 'target_marker_present': required <= selected,
                'target_marker_new': required <= selected, 'wrong_entity_added': len(selected-required),
                'unresolved_structural_roles': len(trace.get('scope_operand_selection',{}).get('unresolved_roles',[])) if arm=='C' else 'not_measured',
                'source_doc_coverage': json.dumps(sorted({source.doc_id for source in base+extra})),
                'prompt_utf8_bytes': len(source_prompt(ROOT, question, base+extra).encode()),
                'actual_context_tokens': 'not_measured', 'probe_seconds': time.perf_counter()-start,
                'api_cost_dollars':'0','answer_correctness':'not_measured'})
            receipts.append({'id':name,'arm':arm,'trace':trace})
    with (OUT / 'OFFLINE_ABLATION_RESULTS.csv').open('x', newline='') as stream:
        writer = csv.DictWriter(stream, list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    with (OUT / 'SELECTION_TRACES.json').open('x') as stream:
        json.dump(receipts, stream, indent=2)
    print(json.dumps(rows, indent=2))


if __name__ == '__main__':
    main()
