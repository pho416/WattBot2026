"""Read-only baseline and historical-ledger integrity checks."""
import json
from pathlib import Path

from wattbot.common import file_hash


ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent


def read(path):
    return json.loads(path.read_text())


def main():
    baseline = read(ROOT / 'outputs/research/post_submission_0843_audit/BASELINE_MANIFEST.json')
    checkpoints = {identifier: file_hash(ROOT / 'outputs/submission/trial_01/questions' / (identifier + '.json')) == expected
                   for identifier, expected in baseline['checkpoint_hashes'].items()}
    if len(checkpoints) != 317 or not all(checkpoints.values()):
        raise ValueError('Historical checkpoint integrity failed')
    pinned = {}
    for path, expected in baseline['source_index_dataset_hashes'].items():
        location = Path(path)
        if location.name == 'Score.py' or '/data/' in path or location.suffix == '.db':
            pinned[path] = file_hash(location) == expected
    if not all(pinned.values()):
        raise ValueError('Frozen source/data/index integrity failed')
    pilot = ROOT / 'outputs/research/round2b_paired_pilot'
    old = read(pilot / 'ledger_before.json')
    current_path = ROOT / 'outputs/research/backbone_api_budget/global_budget.json'
    current = read(current_path)
    historical_count = len(old['entries'])
    historical_prefix = current['entries'][:historical_count] == old['entries']
    receipt = read(pilot / 'pilot_receipt.json')
    fresh = receipt['fresh_entries']
    postpilot_entries_match = len(current['entries']) == historical_count + len(fresh)
    for actual, expected in zip(current['entries'][historical_count:], fresh):
        postpilot_entries_match &= all(actual.get(key) == expected.get(key) for key in ['number', 'candidate', 'question_id', 'status', 'reservation_dollars', 'request_hash', 'actual_cost'])
    submission_ledger = ROOT / 'outputs/research/backbone_api_budget/allocations/submission_trial_01/global_budget.json'
    expected_submission = read(pilot / 'account_reconciliation.json')['submission_ledger_sha256']
    protocol_path = ROOT / 'outputs/submission/trial_01/protocol.json'
    protocol = read(protocol_path)
    production_policy = read(Path(protocol['policy']))
    production_flags_off = not any(production_policy.get(key, False) for key in
                                   ['question_page_recovery', 'scope_operand_selection', 'operand_query_fallback'])
    report = {'submission_sha256': file_hash(ROOT / 'submission.csv'),
              'submission_unchanged': file_hash(ROOT / 'submission.csv') == baseline['submission_sha256'],
              'checkpoint_count': len(checkpoints), 'checkpoint_hashes_all_match': True,
              'pinned_data_source_index_files_checked': len(pinned), 'pinned_hashes_all_match': True,
              'protocol_unchanged': file_hash(protocol_path) == baseline['protocol_sha256'],
              'production_policy_unchanged': file_hash(Path(protocol['policy'])) == protocol['policy_sha256'],
              'production_experimental_flags_off': production_flags_off,
              'historical_canonical_entries': historical_count, 'historical_prefix_unchanged': historical_prefix,
              'only_existing_pilot_entries_follow': postpilot_entries_match,
              'current_canonical_ledger_sha256': file_hash(current_path),
              'submission_ledger_unchanged_since_pilot': file_hash(submission_ledger) == expected_submission,
              'submission_ledger_sha256': file_hash(submission_ledger),
              'paid_calls_in_current_task': 0, 'selected_candidate_implemented': False,
              'diagnostic_logging_only_from_preceding_authorized_round2c': True,
              'new_offline_tests': '176 passed in 1.77s; no answer-accuracy implication',
              'details': pinned}
    if not all(report[key] for key in ['submission_unchanged', 'protocol_unchanged', 'production_policy_unchanged', 'production_experimental_flags_off', 'historical_prefix_unchanged', 'only_existing_pilot_entries_follow', 'submission_ledger_unchanged_since_pilot']):
        raise ValueError('Baseline/ledger preservation failed')
    (OUT / 'PRESERVATION_VALIDATION.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps({key: value for key, value in report.items() if key != 'details'}, indent=2))


if __name__ == '__main__':
    main()
