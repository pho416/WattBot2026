"""Offline replay of authenticated smoke request sources; never dispatches inference."""
import asyncio
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

from wattbot.contracts import Question
from wattbot.corpus import Corpus
from wattbot.scientific import native_packets
from wattbot.kohaku_recovery import page_terms, recover_geometry_tables, recover_question_pages
from wattbot.source_selection import source_prompt
from wattbot.api_budget import ModelLimit
from wattbot.kohaku_production import KohakuWattBot
from wattbot.contracts import EvidenceError, ContractError
from wattbot.operand_verification import verify_operand_bindings
from wattbot.source_selection import evaluate_source_bound
from wattbot.common import file_hash
from dataclasses import asdict

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
LEDGER = ROOT / 'outputs/research/backbone_api_budget/allocations/campaign_candidate20261116'

def read(path):
    return json.loads(path.read_text())

def store():
    path = ROOT / 'outputs/research/round2_repository_gap_check/check_offline.py'
    spec = importlib.util.spec_from_file_location('readonly_native', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    protocol = read(ROOT / 'outputs/submission/trial_01/protocol.json')
    return module.ReadOnlyNativeRecords(Path(protocol['index']) / 'native.db')

async def sources(number, records, corpus):
    prompt = read(LEDGER / f'request-{number:04d}.json')['messages'][1]['content']
    original = json.loads(prompt)['original_sources']
    evidence = []
    for source in original:
        node = await records.get_node(source['id'].removeprefix('kohaku:'))
        assert node.text == ''.join(line['text'] for line in source['lines'])
        assert node.metadata['document_id'] == source['doc_id']
        assert node.metadata['page'] == source['page']
        evidence.append(dict(node_id=node.node_id, doc_id=source['doc_id'],
                             page=source['page'], text=node.text, metadata=node.metadata))
    return native_packets({'evidence': evidence}, corpus), evidence

async def main():
    records, corpus = store(), Corpus.load(ROOT)
    results = {}
    inputs = read(ROOT / 'outputs/runs/campaign_20261116_candidate_smoke_v2/inputs.json')
    for qid, first, second in [('q222', 3, 4), ('q243', 7, 8), ('q133', 11, 12)]:
        question = Question.from_dict(next(q for q in inputs if q['id'] == qid))
        initial, _ = await sources(first, records, corpus)
        final, evidence = await sources(second, records, corpus)
        raw = json.loads(read(LEDGER / f'response-{first:04d}.json')['choices'][0]['message']['content'])
        terms = page_terms(question.question)
        ranks = {}
        for p in final:
            ranks[p.doc_id] = max(ranks.get(p.doc_id, 0), len(terms & page_terms(p.text)))
        geometry, geometry_trace = recover_geometry_tables(question, corpus, final, {},
            prompt_builder=lambda q, p: source_prompt(ROOT, q, p))
        pages, page_trace = await recover_question_pages(SimpleNamespace(store=records), question, corpus,
            raw, final, prompt_builder=lambda q, p: source_prompt(ROOT, q, p))
        # Authenticate the boundary between native recovery and the original
        # six-packet hierarchy complement, using the exact saved final prompt.
        import wattbot.kohaku_recovery as recovery
        previous_limit = recovery.PAGE_RECOVERY_LIMITS['documents']
        recovery.PAGE_RECOVERY_LIMITS['documents'] = 8
        try:
            old_pages, old_trace = await recover_question_pages(SimpleNamespace(store=records),
                question, corpus, raw, final[:-6], prompt_builder=lambda q,p: source_prompt(ROOT,q,p))
        finally:
            recovery.PAGE_RECOVERY_LIMITS['documents'] = previous_limit
        assert [p.id for p in old_pages] == [p.id for p in final[-6:]], 'Unproven recovery split'
        # Frozen retrieval boundary replay, not a new dense search or LLM call.
        # The receipt above proves the exact original native+hierarchy union.
        initial_ids = {p.id for p in initial}
        recorded_native = [p for p in final[:-6] if p.id not in initial_ids]
        replay_calls = []
        class RecordedPipeline:
            store = records
            async def retrieve(self, text):
                queries = await self._planner.plan(text)
                assert text == question.question and queries == raw['recovery_queries']
                replay_calls.append(queries)
                return SimpleNamespace(snippets=[await records.get_node(p.chunk_id) for p in recorded_native])
        run = ROOT / 'outputs/runs/campaign_20261116_candidate_smoke_v2'
        protocol = read(run / 'protocol.json')
        replay_policy = read(run / 'policy.json')
        replay_policy['source_hashes'] = {path: file_hash(Path(path)) for path in replay_policy['source_hashes']}
        replay_policy['offline_replay_only'] = True
        policy_path = OUT / 'replay_policy.json'
        policy_path.write_text(json.dumps(replay_policy, indent=2)+'\n')
        bot = KohakuWattBot(ROOT, Path(protocol['reference']), Path(protocol['index']), None,
                           ModelLimit(**protocol['limits']), policy_path)
        bot.pipeline = RecordedPipeline()
        original_nodes = [await records.get_node(p.chunk_id) for p in initial]
        native_response = read(LEDGER / f'response-{first-1:04d}.json')['choices'][0]['message']['content']
        native_raw = json.loads(native_response[native_response.index('{'):native_response.rindex('}')+1])
        native = {'status': 'answer', 'submission': dict(native_raw, id=qid, answer_unit=question.answer_unit),
                  'evidence': [dict(doc_id=n.metadata['document_id'], node_id=n.node_id,
                    page=n.metadata['page'], text=n.text, metadata=n.metadata) for n in original_nodes]}
        actual_prompts = []
        class RecordedCompletion:
            calls = []
            def __call__(self, system, prompt):
                actual_prompts.append(prompt)
                number = first if len(actual_prompts) == 1 else second
                return {'content': read(LEDGER / f'response-{number:04d}.json')['choices'][0]['message']['content']}
        try:
            replay_result, _ = await bot.refine_native(question, native, complete=RecordedCompletion())
            replay_status, replay_trace = 'ACCEPT', replay_result['recovery_trace']
        except EvidenceError as exc:
            replay_status, replay_trace = 'REJECT', exc.recovery_trace
        packed = json.loads(actual_prompts[-1])['original_sources']
        (OUT / f'{qid}_replayed_prompt.json').write_text(actual_prompts[-1]+'\n')
        # Independent verifier-only check: successful historical proof evaluated
        # against newly recovered evidence. Never passed to model completion.
        new_packets = list(initial)
        for source in packed[len(initial):]:
            if source['source_kind'] == 'original_pdf_geometry_table':
                new_packets.extend(p for values in bot._table_cache.values() for p in values if p.id == source['id'])
            else:
                node = await records.get_node(source['id'].removeprefix('kohaku:'))
                new_packets.extend(native_packets({'evidence':[dict(doc_id=node.metadata['document_id'],
                    node_id=node.node_id, page=node.metadata['page'], text=node.text, metadata=node.metadata)]}, corpus))
        historical = read(ROOT / f'outputs/research/round2e2_paid_pilot/predictions/CANDIDATE/{qid}.json')
        verifier_result = None
        try:
            proof = evaluate_source_bound(ROOT, historical['proof_attempts'][-1]['raw_proof'], question, new_packets)
            verify_operand_bindings(question, proof, new_packets)
            verifier_result = {'status':'ACCEPT', 'submission':proof['submission']}
        except (EvidenceError, ContractError, KeyError) as exc:
            verifier_result = {'status':'REJECT', 'reason':str(exc)}
        results[qid] = dict(initial_ids=[p.id for p in initial], final_ids=[p.id for p in final],
            recovery_queries=raw.get('recovery_queries'), ranks=sorted(ranks.items(), key=lambda p:-p[1]),
            geometry=geometry_trace, page_recovery=page_trace,
            recovered_ids=[p.id for p in pages], original_recovery_split_verified=True,
            original_eligible_documents=old_trace['eligible_documents'],
            original_question_queries=json.loads(read(LEDGER / f'response-{first-2:04d}.json')['choices'][0]['message']['content']),
            original_requests_sha256={str(n): file_hash(LEDGER / f'request-{n:04d}.json') for n in (first,second)},
            replay_status=replay_status, replay_trace=replay_trace,
            replay_retrieval_queries=replay_calls,
            replay_final_ids=[p['id'] for p in packed], original_model_responses_unchanged=True,
            historical_proof_verifier_only=verifier_result)
        print(qid, 'geometry', replay_trace.get('table_geometry_adapter'),
              'pages', [p.id for p in pages], 'historical_verifier',verifier_result, flush=True)
    (OUT / 'AFTER_REPLAY.json').write_text(json.dumps(results, indent=2)+'\n')

if __name__ == '__main__':
    asyncio.run(main())
