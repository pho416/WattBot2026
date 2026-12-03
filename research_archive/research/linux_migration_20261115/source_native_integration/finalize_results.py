"""Final source-bound production selection, preservation and actual accounting."""
from decimal import Decimal
import difflib
from pathlib import Path
import statistics
import subprocess
import zipfile

from wattbot.api_budget import SharedBudget
from wattbot.common import file_hash, workspace_path
from wattbot.kohaku_production import selected_head
from wattbot.scientific_run import read
from wattbot.storage import save
from wattbot.upstream_mechanisms import PINS

ROOT = Path(__file__).resolve().parents[4]
OUTPUT = Path(__file__).resolve().parent


def run():
    fresh = read(OUTPUT / 'fresh_production/evaluation.json')
    final = read(OUTPUT / 'scope_serialization_replay/evaluation.json')
    failed = read(OUTPUT / 'selection_ablation/evaluation.json')
    assert final['retention_correctness_gate'] and not final['correctness_regressions']
    assert not fresh['correctness_regressions'] and not failed['retention_correctness_gate']
    preservation = read(OUTPUT / 'preservation.json')
    critical = {path: {'before': sha, 'after': file_hash(Path(path))}
                for path, sha in preservation['critical_hashes'].items()}
    assert all(item['before'] == item['after'] for item in critical.values())
    budget = SharedBudget.for_workspace(ROOT)
    receipt = budget.receipt()
    entries = budget._read()['entries']
    assert all(entry['status'] == 'completed' for entry in entries)
    legacy_actual = Decimal(0)
    for item in receipt['legacy']:
        ledger = read(workspace_path(ROOT, item['path']))
        legacy_actual += sum((Decimal(str(entry['actual_cost'])) for entry in ledger['entries']
            if entry.get('status') == 'completed' and 'actual_cost' in entry), Decimal(0))
    tags = {'kohaku_evidence_selection_scientific', 'kohaku_source_span_fresh_native',
            'kohaku_source_span_fresh_scientific', 'kohaku_rate_scope_recovery'}
    new_entries = [entry for entry in entries if entry['candidate'] in tags]
    actual = legacy_actual + Decimal(receipt['new_actual_dollars'])
    save(OUTPUT / 'accounting.json', {'budget': receipt, 'known_legacy_actual_dollars': str(legacy_actual),
        'authenticated_cumulative_actual_dollars': str(actual),
        'uncertain_historical_excess_held_dollars': str(Decimal(receipt['charged_dollars']) - actual),
        'this_continuation_actual_dollars': str(sum((Decimal(entry['actual_cost']) for entry in new_entries), Decimal(0))),
        'this_continuation_physical_requests': len(new_entries),
        'canonical_completed_entries': len(entries), 'uncertain_canonical_entries': 0,
        'reserve_dollars': '0.20', 'authorization_is_global_not_renewed': True})
    sources = list((ROOT / 'wattbot').glob('*.py'))
    sources += [ROOT.parent / 'research_upstream' / name / relative for name, (_, relative, _, _) in PINS.items()]
    policy = read(OUTPUT / 'scope_ablation/experimental_policy.json')
    policy.update(controlled_experiment=False, new_scope_mechanism_promoted=True,
        evidence_complete_selection=False, source_span_selection=True, provisional=True,
        source_hashes={str(path): file_hash(path) for path in sources},
        source_span_evaluation_path=str(OUTPUT / 'scope_serialization_replay/evaluation.json'),
        source_span_evaluation_sha256=file_hash(OUTPUT / 'scope_serialization_replay/evaluation.json'),
        fresh_evaluation_path=str(OUTPUT / 'fresh_production/evaluation.json'),
        fresh_evaluation_sha256=file_hash(OUTPUT / 'fresh_production/evaluation.json'),
        independent_correctness_last_sample=fresh['scores']['production']['answer_correctness'],
        exposed_mechanism_correctness=final['scores']['after']['answer_correctness'],
        independent_90_percent_claim_supported=False,
        source_native_scope='Original TAGOP span grouping + FinQA row renderer only; not their trained models. Native hierarchy/parent expansion and exact question-rate evidence; Decimal arithmetic and source-supported final identifiers.',
        justification='Native backbone remains tied at 10/18 but lower cost/latency provisionally favors Kohaku. Fresh pipeline 7/8, no regressions; exposed scope/identifier mechanism fixes the remaining source-scenario error. Duplicate mandatory schema regresses and stays off. Final configuration still needs independent confirmation.')
    policy_path = OUTPUT / 'production_selection.json'
    save(policy_path, policy)
    assert selected_head(policy_path) == 'source_bound_scientific'
    latencies = {}
    for folder in ['fresh_production', 'selection_ablation', 'scope_ablation']:
        records = [read(path) for path in (OUTPUT / folder / 'questions').glob('*.json')]
        times = [record.get('elapsed_seconds', record.get('ablation_seconds')) for record in records]
        providers = sorted({call.get('provider') or 'not-recorded' for record in records for call in
                            record.get('native_calls', []) + record.get('scientific_calls', record.get('calls', []))})
        latencies[folder] = {'per_question_seconds': {record['id']: record.get('elapsed_seconds', record.get('ablation_seconds')) for record in records},
            'median_seconds': statistics.median(times), 'total_seconds': sum(times), 'providers': providers,
            'limits': 'Includes first-process Jina startup when needed; scope ablation replays seven cases, so its aggregate is not a fresh cohort latency'}
    save(OUTPUT / 'latency.json', latencies)
    status = subprocess.check_output(['git', 'status', '--short'], text=True)
    (OUTPUT / 'git_status.after.txt').write_text(status)
    changes = []
    with zipfile.ZipFile(OUTPUT / 'source_before.zip') as archive:
        before_names = set(archive.namelist())
        for path in list((ROOT / 'wattbot').glob('*.py')) + list((ROOT / 'tests').glob('*.py')) + [ROOT / 'README.md', ROOT / 'THIRD_PARTY_NOTICES.md']:
            name = str(path.relative_to(ROOT))
            before = archive.read(name).decode() if name in before_names else ''
            after = path.read_text()
            if before != after:
                changes.extend(difflib.unified_diff(before.splitlines(True), after.splitlines(True), fromfile='before/' + name, tofile='after/' + name))
    (OUTPUT / 'implementation_delta.patch').write_text(''.join(changes))
    snapshot_paths = list((ROOT / 'wattbot').glob('*.py')) + list((ROOT / 'tests').rglob('*.py')) + list(OUTPUT.glob('*.py'))
    snapshot_paths += [ROOT / name for name in ['README.md', 'THIRD_PARTY_NOTICES.md', 'pyproject.toml', 'requirements.txt', 'WATTBOT_CODEX_MISSION.md']]
    snapshot_paths += [policy_path, OUTPUT / 'upstream_pins.json', OUTPUT / 'SOURCE_NATIVE_RESULTS.md', OUTPUT / 'accounting.json']
    with zipfile.ZipFile(OUTPUT / 'source_after.zip', 'x', zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(set(snapshot_paths)):
            archive.write(path, path.relative_to(ROOT))
    save(OUTPUT / 'final_validation.json', {'critical_artifacts': critical, 'all_critical_artifacts_unchanged': True,
        'score_modified': False, 'indexes_rebuilt': 0, 'gpu_used': False, 'new_research_stacks_installed': False,
        'policy_sha256': file_hash(policy_path), 'selected_head': selected_head(policy_path),
        'final_source_sha256': file_hash(OUTPUT / 'source_after.zip'),
        'tests_log': str(OUTPUT / 'pytest_final.log'), 'tests_log_sha256': file_hash(OUTPUT / 'pytest_final.log'),
        'source_hashes': policy['source_hashes'], 'historical_predictions_preserved': True,
        'canonical_inference_entries_completed': len(entries), 'windows_status_basis': 'explicit USER confirmation, not independently observed'})
    print('FINAL', 'known actual', actual, 'remaining', receipt['remaining_working_dollars'],
          'critical unchanged', True, 'head', selected_head(policy_path))


if __name__ == '__main__':
    run()
