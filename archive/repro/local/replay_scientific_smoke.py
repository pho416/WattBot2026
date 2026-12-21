"""Replay exact recorded source prompts/responses through canonical refine offline."""
from functools import partial
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT), str(Path(__file__).parent)]
from canonical_offline import zero_dispatch
from wattbot.contracts import EvidenceError, EvidencePacket, Question, SourceSpan
from wattbot.corpus.store import Corpus
from wattbot.grounding.scientific import refine
from wattbot.retrieval.source_selection import source_prompt, evaluate_source_bound, SPAN_SYSTEM
from wattbot.grounding.operand_verification import verify_operand_bindings

OUT = ROOT / 'outputs/research/semantic_evidence_program/step6/diagnosis_20261118'
ALLOCATION = ROOT / 'outputs/research/backbone_api_budget/allocations/canonical_3cf31efcf743a61504b9'


def main():
    corpus = Corpus.load(ROOT)
    receipts = []
    for identifier, numbers in [('q222', [3, 4]), ('q243', [7, 8])]:
        requests = [json.loads((ALLOCATION / f'request-{n:04d}.json').read_text()) for n in numbers]
        responses = [json.loads((ALLOCATION / f'response-{n:04d}.json').read_text()) for n in numbers]
        prompts = [json.loads(r['messages'][-1]['content']) for r in requests]
        question = Question.from_dict(prompts[0]['question'])
        rounds = []
        for prompt in prompts:
            packets = []
            for source in prompt['original_sources']:
                assert source['source_kind'] == 'native_kohaku_context' and 'table' not in source
                text = ''.join(line['text'] for line in source['lines'])
                packets.append(EvidencePacket(source['id'], source['doc_id'], source['id'][7:], source['page'],
                    corpus.documents[source['doc_id']]['source_sha256'], text,
                    [SourceSpan(0, len(text), text)], source_kind=source['source_kind']))
            rounds.append(packets)
        calls, verifier_calls = [], []
        def complete(system, prompt):
            i = len(calls)
            assert system == requests[i]['messages'][0]['content']
            if '--after' in sys.argv and i == 1:
                changed = json.loads(prompt)
                assert changed['original_sources'] == prompts[i]['original_sources']
                assert 'Previous model reported missing evidence' in ' '.join(changed['previous_issues'])
            else:
                assert prompt == requests[i]['messages'][-1]['content'], 'Frozen prompt bytes must match'
            calls.append(responses[i]['id'])
            return {'content': responses[i]['choices'][0]['message']['content'], 'response_id': responses[i]['id']}
        def evaluate(raw, q, packets):
            proof = evaluate_source_bound(ROOT, raw, q, packets)
            if proof is not None:
                verifier_calls.append(True)
                proof['operand_binding_verification'] = verify_operand_bindings(q, proof, packets)
            return proof
        def recover(raw, packets, issues):
            # Frozen retrieval packet replay, not newly invented or re-ranked evidence.
            prior = {p.id for p in packets}
            return [p for p in rounds[1] if p.id not in prior], {'frozen_retrieval_packet_replay': True, 'new_provider_calls': 0}
        try:
            with zero_dispatch():
                refine(question, {'submission': {'id': identifier}}, rounds[0], complete,
                    system=SPAN_SYSTEM, prompt_builder=partial(source_prompt, ROOT), proof_evaluator=evaluate,
                    recover_proof=recover, reject_native_fallback=True)
            raise AssertionError('Frozen model insufficiency must remain an abstention')
        except EvidenceError as error:
            assert error.failure_stage == 'model_reported_insufficient_evidence'
            assert len(calls) == 2 and not verifier_calls
            receipts.append({'id': identifier, 'frozen_response_ids': calls, 'canonical_refine_replayed': True,
                'exact_prompt_bytes_and_system_equal': '--after' not in sys.argv,
                'after_change': 'Only retry feedback differs; original_sources and system are identical' if '--after' in sys.argv else None,
                'initial_packets': len(rounds[0]),
                'final_packets': len(rounds[1]), 'source_packet_text_recovered_losslessly_from_prompt_lines': True,
                'failure_stage': error.failure_stage, 'error': str(error), 'operand_verifier_invocations': 0,
                'proof_attempts': error.proof_attempts, 'final_evidence_packets': len(error.evidence), 'new_provider_calls': 0})
    (OUT / ('CANONICAL_REFINE_REPLAY_AFTER.json' if '--after' in sys.argv else 'CANONICAL_REFINE_REPLAY.json')).write_text(json.dumps(receipts, indent=2), encoding='utf-8')
    print(json.dumps([{k:v for k,v in r.items() if k != 'proof_attempts'} for r in receipts], indent=2))


if __name__ == '__main__':
    main()
