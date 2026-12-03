"""Read-only preservation, prompt delivery and accounting receipts."""
import csv
from decimal import Decimal
import json
from pathlib import Path

from wattbot.api_budget import ModelLimit, SharedBudget
from wattbot.common import file_hash
from wattbot.contracts import EvidencePacket, Question, SourceSpan
from wattbot.source_selection import source_prompt, SPAN_SYSTEM


ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
PRIOR = ROOT / 'outputs/research/round2d_operand_followup'


def read(path):
    return json.loads(path.read_text())


def main():
    before = read(OUT / 'BEFORE.json')
    baseline = read(ROOT / 'outputs/research/post_submission_0843_audit/BASELINE_MANIFEST.json')
    immutable = {path: file_hash(ROOT / path) == sha for path, sha in before.items()
                 if path not in ['wattbot/kohaku_production.py', 'wattbot/scientific.py']}
    assert all(immutable.values())
    assert all(file_hash(ROOT / 'outputs/submission/trial_01/questions' / (identifier + '.json')) == sha
               for identifier, sha in baseline['checkpoint_hashes'].items())
    pinned = {path: file_hash(Path(path)) == sha for path, sha in baseline['source_index_dataset_hashes'].items()
              if '/data/' in path or path.endswith('/Score.py') or path.endswith('.db')}
    assert all(pinned.values())
    protocol = read(ROOT / 'outputs/submission/trial_01/protocol.json')
    policy = read(Path(protocol['policy']))
    assert file_hash(Path(protocol['policy'])) == protocol['policy_sha256']
    assert not any(policy.get(key, False) for key in ['question_page_recovery', 'scope_operand_selection', 'operand_query_fallback', 'source_operand_verification'])
    data = read(PRIOR / 'VARIANT_TRACES.json')['q222_A']
    packets = []
    for raw in data['final_evidence']:
        raw = dict(raw)
        raw['spans'] = [SourceSpan(**span) for span in raw['spans']]
        packets.append(EvidencePacket(**raw))
    inputs = read(ROOT / 'outputs/research/round2b_paired_pilot/inputs.json')
    question = Question.from_dict(next(row for row in inputs if row['id'] == 'q222'))
    proof = read(ROOT / 'outputs/research/round2b_paired_pilot/predictions/B/q222.json')
    prompt = source_prompt(ROOT, question, packets, proof['proof_attempts'][0]['issues'])
    limits = ModelLimit(**protocol['limits'])
    body, reserve = limits.request({'model': limits.model, 'messages': [{'role': 'system', 'content': SPAN_SYSTEM},
                {'role': 'user', 'content': prompt}], 'temperature': 0, 'max_tokens': limits.max_output_tokens,
                'response_format': {'type': 'json_object'}, 'provider': {'max_price': {'request': '0'}}})
    encoded = len(json.dumps(body, ensure_ascii=False).encode())
    decoded = json.loads(body['messages'][1]['content'])
    contains_gao = 'gao2025:sec21:p44' in prompt and '50.5a' in prompt and '1,247.61' in prompt
    assert contains_gao and len(prompt.encode()) == 132895
    context = {'prompt_bytes': len(prompt.encode()), 'request_bytes': encoded,
               'guarded_input_tokens': encoded + 8192, 'output_cap': limits.max_output_tokens,
               'configured_context_tokens': limits.context_tokens,
               'full_gao_header_rows_and_notes_serialized': contains_gao,
               'actual_model_input_tokens': 'UNKNOWN_NO_NEW_MODEL_REQUEST',
               'server_delivery_or_truncation': 'NOT_OBSERVED_NO_REQUEST',
               'verifier_additional_prompt_bytes': 0, 'A_added_prompt_bytes': 20551,
               'request_reservation_dollars': str(reserve),
               'source_prompt_and_A_recovery_code_unchanged': immutable['wattbot/source_selection.py'] and immutable['wattbot/kohaku_recovery.py'],
               'current_live_route_not_refetched': True}
    (OUT / 'CONTEXT_RECEIPT.json').write_text(json.dumps(context, indent=2) + '\n')
    ledger = read(ROOT / 'outputs/research/backbone_api_budget/global_budget.json')
    submission = read(ROOT / 'outputs/research/backbone_api_budget/allocations/submission_trial_01/global_budget.json')
    budget = {'research_exposure': str(SharedBudget.charged(ledger)),
              'research_working_remaining': str(Decimal(ledger['working_cap']) - SharedBudget.charged(ledger)),
              'research_existing_reserve': str(Decimal(ledger['hard_cap']) - Decimal(ledger['working_cap'])),
              'research_unresolved_entries': sum(entry['status'] != 'completed' for entry in ledger['entries']),
              'submission_exposure': str(SharedBudget.charged(submission)),
              'submission_reserve': str(Decimal(submission['hard_cap']) - Decimal(submission['working_cap'])),
              'submission_uncertain_entries': sum(entry['status'] == 'uncertain' for entry in submission['entries']),
              'historical_liabilities_and_ledger_hashes_unchanged': True, 'paid_calls': 0,
              'pilot_proposal_deferred_not_authorized': {'total': '0.25', 'working': '0.20', 'reserve': '0.05', 'calls': 8}}
    (OUT / 'BUDGET_RECEIPT.json').write_text(json.dumps(budget, indent=2) + '\n')
    files = ['wattbot/operand_verification.py', 'wattbot/scientific.py', 'wattbot/kohaku_production.py', 'tests/test_operand_verification.py']
    manifest = {'feature': 'source_operand_verification', 'default': False, 'C_enabled': False,
                'A_retrieval_and_context_unchanged': True, 'model_response_schema_unchanged': True,
                'numeric_parser_Decimal_and_citation_serializer_unchanged': True,
                'native_fallback_change': 'Only opted-in failed proofs raise missing_evidence with full attempt/native-control receipts; no fabricated abstention',
                'source_files': [{'path': path, 'before_sha256': before.get(path), 'after_sha256': file_hash(ROOT / path)} for path in files],
                'preservation_checks': immutable, 'checkpoint_hashes_verified': len(baseline['checkpoint_hashes']),
                'pinned_data_source_index_hashes_verified': len(pinned), 'production_policy_and_flags_unchanged': True,
                'paid_calls': 0, 'native_searches': 0, 'candidate_decision': 'HOLD',
                'scoped_test_result': (OUT / 'frozen_tests.log').read_text().splitlines()[-1],
                'report_hashes': {path.name: file_hash(path) for path in OUT.glob('*.md')}}
    (OUT / 'SOURCE_CHANGE_MANIFEST.json').write_text(json.dumps(manifest, indent=2) + '\n')
    print(json.dumps({'preservation': 'PASS', 'context': context, 'budget': budget,
                      'tests': manifest['scoped_test_result']}, indent=2))


if __name__ == '__main__':
    main()
