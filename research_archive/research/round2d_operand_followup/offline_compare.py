"""Controlled saved-trajectory comparisons and one fresh native retrieval, no LLM."""
import asyncio
import csv
from dataclasses import asdict
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import time
from types import SimpleNamespace

from wattbot.api_budget import ModelLimit
from wattbot.common import file_hash
from wattbot.contracts import ContractError, EvidencePacket, Question, SourceSpan
from wattbot.diagnostic_trace import PipelineDiagnostics
from wattbot.kohaku_live import pipeline
from wattbot.kohaku_recovery import operand_recovery_queries, recover_incomplete, recover_native
from wattbot.corpus import Corpus
from wattbot.production_run import configure_native_environment
from wattbot.source_selection import SPAN_SYSTEM, source_prompt


ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
PILOT = ROOT / 'outputs/research/round2b_paired_pilot'
PRIOR = ROOT / 'outputs/research/round2c_evidence_chain_diagnosis'


def read(path):
    return json.loads(path.read_text())


def packet(raw):
    data = dict(raw)
    data['spans'] = [SourceSpan(**span) for span in data['spans']]
    return EvidencePacket(**data)


def text_normalized(text):
    return re.sub(r'\s+', ' ', text.replace('–', '-')).casefold()


class NoPaidCalls:
    def call(self, *args, **kwargs):
        raise ContractError('All LLM calls are forbidden in ROUND2D')


class RecordedPipeline:
    def __init__(self, store, records):
        self.store = store
        self.records = records
        self.calls = []

    async def retrieve(self, question):
        queries = await self._planner.plan(question)
        self.calls.append(queries)
        record = self.records[tuple(queries)]
        snippets = []
        for source in record['evidence']:
            node = await self.store.get_node(source['node_id'])
            if node.text != source['text'] or node.metadata['document_id'] != source['doc_id']:
                raise ContractError('Recorded native source differs from frozen index')
            snippets.append(node)
        return SimpleNamespace(snippets=snippets)


class CountedStore:
    def __init__(self, original):
        self.original = original
        self.reads = 0
        self.expansions = 0

    async def get_node(self, identifier):
        self.reads += 1
        return await self.original.get_node(identifier)

    async def get_context(self, identifier, **kwargs):
        self.expansions += 1
        assert kwargs == {'parent_depth': 1, 'child_depth': 0}
        node = await self.get_node(identifier)
        result = [node]
        if node.parent_id:
            result.append(await self.get_node(node.parent_id))
        return result


def recall(identifier, gold_document, packets):
    target = [source for source in packets if source.doc_id == gold_document]
    if identifier == 'q222':
        complete = [source for source in target if all(needle in text_normalized(source.text)
                    for needle in ['gemma2', 'bloom', '1,247.61', '50.5', 'tco2e', 'manufacturing'])]
        return int(bool(target)), int(bool(complete)), 2 if complete else 0, 2, complete
    if identifier == 'q243':
        complete = [source for source in target if '6.1 billion' in text_normalized(source.text) and 'parameter' in source.text.lower()]
        return int(bool(target)), int(bool(complete)), int(bool(complete)), 1, complete
    if identifier == 'q133':
        complete = [source for source in target if all(needle in text_normalized(source.text)
                    for needle in ['1-2 req/s', 'h100', 'underutilized', 'exorbitant'])]
        return int(bool(target)), int(bool(complete)), int(bool(complete)), 1, complete
    return int(bool(target)), 'NOT_REANNOTATED', 'NA_CATEGORICAL', 'NA_CATEGORICAL', []


async def main():
    configure_native_environment(ROOT)
    os.environ['OPENROUTER_API_KEY'] = 'OFFLINE_NO_DISPATCH'
    ids = {'q222', 'q243', 'q133', 'q338', 'q135', 'q213', 'q291'}
    split = read(ROOT / 'data/splits/retrieval_seed2026.json')
    locked = read(ROOT / 'outputs/research/LOCKED_DEV_EVAL_MANIFEST.json')
    assert ids <= set(split['development']) - set(locked['question_ids'])
    assert not ids & set(split['validation'])
    questions, gold_documents = {}, {}
    with (ROOT / 'data/raw/train_QA.csv').open(encoding='utf-8-sig', newline='') as stream:
        for row in csv.DictReader(stream):
            if row['id'] not in ids:
                continue
            questions[row['id']] = Question.from_dict({key: row[key] for key in ['id', 'question', 'answer_unit']})
            import ast
            gold_documents[row['id']] = ast.literal_eval(row['ref_id'])[0]
    protocol = read(ROOT / 'outputs/submission/trial_01/protocol.json')
    original = Path(protocol['index']) / 'native.db'
    original_sha = file_hash(original)
    working = OUT / 'index_copy'
    working.mkdir(exist_ok=True)
    if not (working / 'native.db').exists():
        shutil.copy2(original, working / 'native.db')
    assert file_hash(working / 'native.db') == original_sha
    limits = ModelLimit(**protocol['limits'])
    queries = operand_recovery_queries(questions['q222'])
    fresh_path = OUT / 'FRESH_NATIVE_RETRIEVAL.json'
    if fresh_path.exists():
        fresh = read(fresh_path)
        assert fresh['queries'] == queries
        expected_index = read(PRIOR / 'OFFLINE_RETRIEVAL_SUMMARY.json')['original_index_sha256']
        assert original_sha == expected_index
    else:
        module, native = pipeline(ROOT, Path(protocol['reference']), working, NoPaidCalls(), limits, 'offline')
        diagnostics = PipelineDiagnostics()
        diagnostics.begin(questions['q222'])
        native = diagnostics.attach(native)
        started = time.perf_counter()
        fresh_packets, fresh = await recover_native(native, questions['q222'], Corpus.load(ROOT), queries)
        fresh['raw_candidates'] = [item for event in diagnostics.events if event['stage'] == 'initial_dense_candidates' for item in event['candidates']]
        fresh['fresh_native_elapsed_seconds'] = time.perf_counter() - started
        fresh['physical_dense_searches'] = len(queries)
        fresh['new_offline_observation'] = True
        fresh['frozen_index_sha256'] = original_sha
        fresh_path.write_text(json.dumps(fresh, indent=2) + '\n')
    print('Fresh q222 native queries', queries, 'Gao matches', [(index + 1, item['node_id']) for index, item in enumerate(fresh['raw_candidates']) if item['doc_id'] == gold_documents['q222']], flush=True)
    spec = importlib.util.spec_from_file_location('round2d_reader', ROOT / 'outputs/research/round2_repository_gap_check/check_offline.py')
    reader_module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(reader_module)
    store = CountedStore(reader_module.ReadOnlyNativeRecords(original))
    corpus = Corpus.load(ROOT)
    rows, traces = [], {}
    cases = {identifier: read(PILOT / 'predictions/B' / (identifier + '.json')) for identifier in ['q222', 'q243', 'q133']}
    for summary in read(PRIOR / 'EXPOSED_DEVELOPMENT_TRACES.json'):
        if summary['id'] not in cases:
            cases[summary['id']] = read(ROOT / summary['record_path'])
    for identifier in sorted(ids):
        record = cases[identifier]
        by_id = {item['id']: packet(item) for item in record['evidence']}
        first = record['proof_attempts'][0]
        base = [by_id[source_id] for source_id in first['evidence_ids']]
        baseline_bytes = len(source_prompt(ROOT, questions[identifier], base, first['issues']).encode())
        existing_queries = (record.get('recovery_trace') or {}).get('queries', [])
        records = {}
        if existing_queries:
            records[tuple(existing_queries)] = record['recovery_trace']
        if identifier == 'q222':
            records[tuple(queries)] = fresh
        for variant, followup, scope in [('B', False, False), ('C', False, True), ('A', True, False), ('A+C', True, True)]:
            observed = RecordedPipeline(store, records)
            start_reads, start_expansions = store.reads, store.expansions
            began = time.perf_counter()
            if len(record['proof_attempts']) == 1:
                extra, trace = [], {'skipped': 'historically accepted first proof; no recovery callback'}
            else:
                builder = lambda question, sources: source_prompt(ROOT, question, sources, first['issues'])
                def request_check(prompt):
                    limits.request({'model': limits.model, 'messages': [{'role': 'system', 'content': SPAN_SYSTEM},
                                   {'role': 'user', 'content': prompt}], 'max_tokens': limits.max_output_tokens,
                                   'temperature': 0, 'response_format': {'type': 'json_object'},
                                   'provider': {'max_price': {'request': '0'}}})
                extra, trace = await recover_incomplete(observed, questions[identifier], corpus, first['raw_proof'],
                    base, first['issues'], {}, question_page_recovery=True, prompt_builder=builder,
                    request_check=request_check, scope_operand_selection=scope, operand_query_fallback=followup)
            combined = list({source.id: source for source in base + extra}.values())
            prompt = source_prompt(ROOT, questions[identifier], combined, first['issues'])
            body, reserve = limits.request({'model': limits.model, 'messages': [{'role': 'system', 'content': SPAN_SYSTEM},
                                   {'role': 'user', 'content': prompt}], 'max_tokens': limits.max_output_tokens,
                                   'temperature': 0, 'response_format': {'type': 'json_object'},
                                   'provider': {'max_price': {'request': '0'}}})
            doc_recall, passage_recall, operands, expected, complete = recall(identifier, gold_documents[identifier], combined)
            pool = trace.get('operand_followup', {}).get('retention', trace.get('question_page_recovery', {}))
            new_ids = [source.id for source in combined if source.id not in {source.id for source in base}]
            wrong = sum(bool(re.search(r'gemma\s+2b\s*\+\s*9b', source.text, re.I)) for source in combined) if identifier == 'q222' else 'NOT_FULLY_ANNOTATED'
            raw_rank = 'HISTORICAL_UNKNOWN'
            expanded = 'HISTORICAL_UNKNOWN'
            if trace.get('operand_followup'):
                raw_rank = next((index + 1 for index, item in enumerate(fresh['raw_candidates']) if item['doc_id'] == gold_documents[identifier]), 'NOT_FOUND')
                expanded = next((index + 1 for index, item in enumerate(fresh['evidence']) if item['node_id'] in {source.chunk_id for source in complete}), 'NOT_FOUND')
            rows.append({'id': identifier, 'variant': variant, 'query_origin': 'question_only' if trace.get('operand_followup') else ('accepted_no_recovery' if not observed.calls else 'existing_plan'),
                         'queries': json.dumps(observed.calls), 'initial_candidate_rank': raw_rank,
                         'expanded_parent_position': expanded,
                         'final_required_packet_position': next((index + 1 for index, source in enumerate(combined) if source in complete), 'NOT_FOUND_OR_NOT_ANNOTATED'),
                         'added_required_packet_position': next((index + 1 for index, source_id in enumerate(new_ids) if source_id in {source.id for source in complete}), 'NOT_NEW_OR_ABSENT'),
                         'required_document_all_recall': doc_recall, 'required_passage_all_recall': passage_recall,
                         'required_operands_available': operands, 'required_operand_count': expected,
                         'new_unique_packets': len(new_ids), 'bounded_stage_packets': len(pool.get('selected_ids', [])),
                         'bounded_stage_prompt_bytes': pool.get('new_prompt_bytes', 0),
                         'context_prompt_bytes': len(prompt.encode()), 'context_delta_bytes': len(prompt.encode()) - baseline_bytes,
                         'request_utf8_bytes': len(json.dumps(body, ensure_ascii=False).encode()),
                         'conservative_input_token_bound': len(json.dumps(body, ensure_ascii=False).encode()) + 8192,
                         'actual_model_input_tokens': 'NOT_MEASURED_NO_LLM',
                         'conservative_request_reservation': str(reserve), 'wrong_scope_packets_observed': wrong,
                         'duplicate_packet_ids': len(combined) - len({source.id for source in combined}),
                         'native_replayed_queries': sum(len(query_list) for query_list in observed.calls),
                         'physical_dense_searches_this_variant': 0,
                         'node_reads': store.reads - start_reads, 'parent_expansions': store.expansions - start_expansions,
                         'elapsed_seconds': time.perf_counter() - began,
                         'citation_provenance_valid': all(source.doc_id in corpus.documents and source.source_sha256 == corpus.documents[source.doc_id]['source_sha256'] and type(source.page) is int for source in combined),
                         'added_budget_pass': len(pool.get('selected_ids', [])) <= 6 and pool.get('new_prompt_bytes', 0) <= 32768,
                         'answer_accuracy': 'NOT_MEASURED', 'scope_year_alignment': 'VERIFIED_REQUIRED_SOURCE_ONLY' if complete else 'UNPROVEN_OR_NOT_ANNOTATED'})
            traces[identifier + '_' + variant] = {'trace': trace, 'selected_new_ids': new_ids,
                                                'final_evidence': [asdict(source) for source in combined]}
            print(identifier, variant, 'doc', doc_recall, 'passage', passage_recall, 'operands', operands,
                  'selected', pool.get('selected_ids'), 'delta', len(prompt.encode()) - baseline_bytes, flush=True)
    store.original.connection.close()
    assert file_hash(original) == original_sha
    for filename in ['BOUNDED_RETENTION_RESULTS.csv', 'OFFLINE_VARIANT_COMPARISON.csv']:
        with (OUT / filename).open('w', newline='') as stream:
            writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
    (OUT / 'VARIANT_TRACES.json').write_text(json.dumps(traces, indent=2) + '\n')
    (OUT / 'OFFLINE_RUN_RECEIPT.json').write_text(json.dumps({'paid_calls': 0, 'fresh_native_queries': queries,
        'physical_dense_searches': len(queries), 'fresh_native_elapsed_seconds': fresh['fresh_native_elapsed_seconds'],
        'frozen_index_sha256': original_sha, 'source_index_unchanged': True,
        'label_ids': sorted(ids), 'rows': len(rows), 'new_index_built': False,
        'comparisons': 'Same saved B first proof per case; B/C/A/A+C. Existing retrieval results replayed; q222 follow-up freshly searched once and shared.'}, indent=2) + '\n')


if __name__ == '__main__':
    asyncio.run(main())
