"""Reuse the existing read-only probe; record the exact experimental source delta."""
import ast
import difflib
import hashlib
import importlib.util
import json
from pathlib import Path
import zipfile


ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
PRIOR = OUT.parent / 'round2_repository_gap_check'


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def main():
    spec = importlib.util.spec_from_file_location('round2_source_probe', PRIOR / 'check_offline.py')
    probe = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(probe)
    probe.OUT = OUT
    probe.main()
    prior_results = json.loads((PRIOR / 'OFFLINE_RESULTS.json').read_text())
    files, patch = [], []
    snapshot = OUT.parent / 'post_submission_0843_audit/baseline/prediction_source_receipts.zip'
    with zipfile.ZipFile(snapshot) as archive:
        for name in sorted(probe.CHANGED):
            baseline = archive.read(name)
            candidate = (ROOT / name).read_bytes()
            files.append({'path': name, 'submitted_baseline_sha256': sha256(baseline),
                'candidate_sha256': sha256(candidate),
                'unchanged_since_previous_gap_check': sha256(candidate) == prior_results['changed_experimental_sources'][name],
                'modified_in_this_task': False,
                'candidate_symbols': [{'name': node.name, 'line': node.lineno}
                    for node in ast.walk(ast.parse(candidate.decode('utf-8')))
                    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))]})
            patch.extend(difflib.unified_diff(baseline.decode('utf-8').splitlines(keepends=True),
                candidate.decode('utf-8').splitlines(keepends=True), fromfile='submitted_baseline/' + name,
                tofile='experimental_candidate/' + name))
    test = ROOT / 'tests/test_question_page_recovery.py'
    manifest = {'status': 'EXPERIMENTAL_OFF_NOT_PROMOTED',
        'intervention': 'bounded question-directed native page recovery',
        'baseline_user_reported_kaggle_score': 0.843,
        'baseline_is_not_fresh_paired_control': True,
        'feature_flag': {'name': 'question_page_recovery', 'default': False, 'active_policy_enabled': False,
            'requires_controlled_experiment': True},
        'files_differing_from_submitted_runtime': files,
        'current_task_changes': [{'path': str(test.relative_to(ROOT)), 'sha256': sha256(test.read_bytes()),
            'purpose': 'Ten additional deterministic proof integration and limitation test cases',
            'pre_task_sha256': None, 'pre_task_hash_note': 'Not recorded; do not invent a hash'}],
        'request_model_unchanged': 'deepseek/deepseek-v4.1-flash-1017',
        'historical_policy_repinned': False,
        'source_policy_behavior': 'Frozen source-hash validation still fails closed; no production promotion or bypass',
        'new_paid_calls': 0, 'new_api_cost_dollars': '0',
        'new_clones_installs_weights': 0,
        'evidence_report': 'OFFLINE_RESULTS.json', 'test_log': 'regression_tests_final.log'}
    assert all(item['unchanged_since_previous_gap_check'] for item in files)
    policy_path = Path(json.loads((ROOT / 'outputs/submission/trial_01/protocol.json').read_text())['policy'])
    assert json.loads(policy_path.read_text()).get('question_page_recovery', False) is False
    with (OUT / 'SOURCE_CHANGE_MANIFEST.json').open('x') as stream:
        json.dump(manifest, stream, indent=2)
    with (OUT / 'candidate_vs_submitted_source.patch').open('x') as stream:
        stream.write(''.join(patch))


if __name__ == '__main__':
    main()
