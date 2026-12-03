"""Read-only preservation/accounting review and derived offline comparisons."""
import collections
import csv
from decimal import Decimal
import hashlib
import json
from pathlib import Path

from wattbot.api_budget import SharedBudget
from wattbot.common import file_hash


ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent


def read(path):
    return json.loads(path.read_text())


def main():
    before = read(OUT / 'BEFORE.json')
    baseline = read(ROOT / 'outputs/research/post_submission_0843_audit/BASELINE_MANIFEST.json')
    protocol = read(ROOT / 'outputs/submission/trial_01/protocol.json')
    checkpoints = {identifier: file_hash(ROOT / 'outputs/submission/trial_01/questions' / (identifier + '.json')) == sha
                   for identifier, sha in baseline['checkpoint_hashes'].items()}
    pinned = {path: file_hash(Path(path)) == sha for path, sha in baseline['source_index_dataset_hashes'].items()
              if '/data/' in path or path.endswith('/Score.py') or path.endswith('.db')}
    immutable = {path: file_hash(ROOT / path) == sha for path, sha in before.items() if not path.startswith('wattbot/')}
    policy = read(Path(protocol['policy']))
    assert len(checkpoints) == 317 and all(checkpoints.values()) and all(pinned.values()) and all(immutable.values())
    assert file_hash(Path(protocol['policy'])) == protocol['policy_sha256']
    assert not any(policy.get(key, False) for key in ['question_page_recovery', 'scope_operand_selection', 'operand_query_fallback'])
    research = read(ROOT / 'outputs/research/backbone_api_budget/global_budget.json')
    submission = read(ROOT / 'outputs/research/backbone_api_budget/allocations/submission_trial_01/global_budget.json')
    accounting = {'research_exposure': str(SharedBudget.charged(research)),
                  'research_remaining_working': str(Decimal(research['working_cap']) - SharedBudget.charged(research)),
                  'research_existing_reserve': str(Decimal(research['hard_cap']) - Decimal(research['working_cap'])),
                  'research_status_counts': dict(collections.Counter(entry['status'] for entry in research['entries'])),
                  'research_reserved_requests': sum(entry['status'] == 'reserved' for entry in research['entries']),
                  'research_unknown_requests': sum(entry['status'] != 'completed' for entry in research['entries']),
                  'submission_exposure': str(SharedBudget.charged(submission)),
                  'submission_remaining_working': str(Decimal(submission['working_cap']) - SharedBudget.charged(submission)),
                  'submission_existing_reserve': str(Decimal(submission['hard_cap']) - Decimal(submission['working_cap'])),
                  'submission_status_counts': dict(collections.Counter(entry['status'] for entry in submission['entries'])),
                  'submission_uncertain_exposure': str(sum((max(Decimal(entry['reservation_dollars']), Decimal(str(entry.get('actual_cost', 0))))
                      for entry in submission['entries'] if entry['status'] == 'uncertain'), Decimal(0))),
                  'historical_liabilities_not_released': True,
                  'pilot_proposal_only': {'total': '0.25', 'working': '0.20', 'reserve': '0.05', 'physical_requests': 8},
                  'model': protocol['limits']['model'], 'existing_enforceable_price_caps': protocol['limits'],
                  'current_provider_credit_and_route_not_refetched': True,
                  'new_spending_authorization': False, 'current_task_paid_cost': '0'}
    (OUT / 'BUDGET_PREFLIGHT.json').write_text(json.dumps(accounting, indent=2) + '\n')
    with (OUT / 'BOUNDED_RETENTION_RESULTS.csv').open() as stream:
        measurements = list(csv.DictReader(stream))
    traces = read(OUT / 'VARIANT_TRACES.json')
    comparisons = []
    for identifier in sorted({row['id'] for row in measurements}):
        by_variant = {row['variant']: row for row in measurements if row['id'] == identifier}
        for baseline_variant, candidate_variant in [('B', 'C'), ('B', 'A'), ('C', 'A+C')]:
            control, candidate = by_variant[baseline_variant], by_variant[candidate_variant]
            old_evidence = traces[identifier + '_' + baseline_variant]['final_evidence']
            new_evidence = traces[identifier + '_' + candidate_variant]['final_evidence']
            unchanged = old_evidence == new_evidence
            comparisons.append({'id': identifier, 'baseline': baseline_variant, 'candidate': candidate_variant,
                                'evidence_byte_structure_unchanged': unchanged,
                                'baseline_required_document_all_recall': control['required_document_all_recall'],
                                'candidate_required_document_all_recall': candidate['required_document_all_recall'],
                                'baseline_required_passage_all_recall': control['required_passage_all_recall'],
                                'candidate_required_passage_all_recall': candidate['required_passage_all_recall'],
                                'baseline_operands': control['required_operands_available'],
                                'candidate_operands': candidate['required_operands_available'],
                                'context_prompt_byte_delta': int(candidate['context_prompt_bytes']) - int(control['context_prompt_bytes']),
                                'reserve_dollar_delta': str(Decimal(candidate['conservative_request_reservation']) - Decimal(control['conservative_request_reservation'])),
                                'answer_correctness_effect': 'NOT_MEASURED'})
    with (OUT / 'OFFLINE_VARIANT_COMPARISON.csv').open('w', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(comparisons[0]))
        writer.writeheader()
        writer.writerows(comparisons)
    source_files = ['wattbot/kohaku_recovery.py', 'wattbot/kohaku_production.py', 'tests/test_operand_followup.py']
    manifest = {'feature': 'operand_query_fallback', 'production_default': False,
                'controlled_experiment_required': True, 'new_selector': False,
                'existing_packer_reused': 'recover_question_pages lexical scoring and optional existing C',
                'candidate_native_pool_only_when_empty_proof_queries': True,
                'scientific_contract_changed': False, 'model_changed': False,
                'sources': [{'path': path, 'before_sha256': before.get(path), 'after_sha256': file_hash(ROOT / path)} for path in source_files],
                'checkpoint_hashes_verified': 317, 'pinned_data_index_source_hashes_verified': len(pinned),
                'immutable_artifact_checks': immutable, 'production_policy_unchanged': True,
                'production_experimental_flags_off': True, 'no_paid_calls': True,
                'no_index_rebuild_or_weights_download': True,
                'comparison_scope': 'seven exposed permitted development diagnostics; no independent validation',
                'historical_candidate_logs': 'UNKNOWN; current q222 candidate ranks are a fresh local replay',
                'public_reference_revisions': str(ROOT / 'outputs/research/round2c_evidence_chain_diagnosis/PUBLIC_SOURCE_REVIEW_MANIFEST.json')}
    target = next(row for row in measurements if row['id'] == 'q222' and row['variant'] == 'A')
    manifest['offline_retention_gate_pass'] = (target['required_document_all_recall'] == '1' and
        target['required_passage_all_recall'] == '1' and target['required_operands_available'] == '2' and
        int(target['new_unique_packets']) <= 6 and int(target['bounded_stage_prompt_bytes']) <= 32768)
    manifest['scope_gate'] = 'HOLD: wrong-model base packets precede the required table; off-scope tail paragraphs remain'
    manifest['ready_for_paid_pilot'] = False
    manifest['final_test_result'] = (OUT / 'frozen_source_tests.log').read_text().splitlines()[-1]
    manifest['final_test_log_sha256'] = file_hash(OUT / 'frozen_source_tests.log')
    manifest['report_sha256'] = {path.name: file_hash(path) for path in OUT.glob('*.md')}
    (OUT / 'SOURCE_CHANGE_MANIFEST.json').write_text(json.dumps(manifest, indent=2) + '\n')
    print(json.dumps({'preservation': {'checkpoints': len(checkpoints), 'pinned_files': len(pinned), 'all_checks_pass': True},
                     'comparisons': len(comparisons), 'A_vs_B_unchanged': sum(row['evidence_byte_structure_unchanged'] for row in comparisons if row['candidate'] == 'A'),
                     'accounting': accounting}, indent=2))


if __name__ == '__main__':
    main()
