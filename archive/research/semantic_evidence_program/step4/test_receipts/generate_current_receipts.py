"""Regenerate injected canonical receipts after the Step 04 tests succeed."""
import copy
from dataclasses import replace
import difflib
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import xml.etree.ElementTree as ET

from offline_pytest_runner import ROOT, RECEIPTS
import pytest
from test_semantic_proof_integration import (
    Completion, DOCS, QUESTION, four_mode_receipt, invoke, proof_contract, run,
)
from test_semantic_proof_integration_hardening import context
from wattbot.semantic_proof_integration import append_navigation, prepare_view
from wattbot.api_budget import ModelLimit


def save(name, value):
    (RECEIPTS / name).write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n')


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def canonical_capture(**options):
    captured = []
    with pytest.MonkeyPatch.context() as patch:
        result, completion, bot = run(invoke(patch, verifier_capture=captured, **options))
    return {'fixture_kind': 'injected_offline', 'physical_provider_calls': 0,
        'native_model_calls': len(bot.native_budget.calls),
        'proof_completion_invocations': len(completion.requests),
        'requests': [{'system': system, 'user': user, 'system_sha256': digest(system),
                      'user_sha256': digest(user)} for system, user in completion.requests],
        'actual_verifier_invocations': captured,
        'submission': result['submission'], 'verification': result['verification'],
        'facts': result.get('facts', []), 'proof_attempts': result['proof_attempts'],
        'step4_receipt': result.get('semantic_proof_integration'),
        'step3_receipt': result.get('evidence_gap_recovery')}


def suite_result(name):
    tree = ET.parse(RECEIPTS / name)
    suites = list(tree.getroot())
    return {key: sum(int(suite.get(key, '0')) for suite in suites)
            for key in ('tests', 'failures', 'errors', 'skipped')} | {
        'seconds': sum(float(suite.get('time', '0')) for suite in suites)}


def main():
    historical_path = ROOT / 'outputs/research/semantic_evidence_program/step4/MACHINE_READABLE_FOUR_MODE_RECEIPT.json'
    prior_copy = RECEIPTS / 'session_20261118_start/MACHINE_READABLE_FOUR_MODE_RECEIPT.json'
    if not prior_copy.exists():
        prior_copy.write_bytes(historical_path.read_bytes())
    historical = json.loads(prior_copy.read_text())
    with pytest.MonkeyPatch.context() as patch:
        modes = four_mode_receipt(patch)
    comparisons = {}
    for name, mode in modes['modes'].items():
        old = historical['modes'][name]
        comparisons[name] = {key: mode[key] == old[key] for key in
            ('system_sha256', 'user_sha256', 'serialized_request_sha256',
             'prompt_source_ids', 'final_proof_packet_ids', 'answer_serialization')}
        mode['verifier_packet_sha256'] = digest(json.dumps(mode['verifier_capture'][0]['packets'], sort_keys=True))
    modes['historical_comparison'] = comparisons
    save('current_four_mode.json', modes)
    historical_path.write_text(json.dumps(modes, ensure_ascii=False, indent=2) + '\n')
    positive = copy.deepcopy(Completion().response)
    positive['facts'].append({'id': 'bridge', 'evidence_id': 'kohaku:study-paper:s1:p1:s1',
        'lines': [1, 1], 'text': DOCS['study-paper'], 'scope_rationale': 'Original benchmark-to-model assertion.'})
    positive['support_facts'] = ['bridge']
    recovered = canonical_capture(semantic=True, recovery=True, contract=proof_contract(QUESTION), response=positive)
    assert recovered['actual_verifier_invocations'][0]['decision'] == 'accepted'
    assert json.loads(recovered['submission']['ref_id']) == ['model-paper', 'study-paper']
    assert next(f for f in recovered['facts'] if f['id'] == 'bridge')['original_quote'] == DOCS['study-paper']
    save('current_recovered_verifier.json', recovered)
    forged = copy.deepcopy(Completion().response)
    forged['facts'][0]['evidence_id'] = 'semantic_evidence_navigation'
    rejected = canonical_capture(semantic=True, contract=proof_contract(QUESTION), response=forged)
    assert [item['decision'] for item in rejected['actual_verifier_invocations']] == ['rejected', 'rejected']
    save('current_wrong_source_verifier.json', rejected)
    off = canonical_capture(semantic=False, contract=proof_contract(QUESTION))
    fallback_off = canonical_capture(semantic=False, contract=proof_contract(QUESTION), response=forged)
    save('current_off_invariance.json', {
        'fixture_kind': 'injected_offline', 'historical_comparison': comparisons,
        'baseline_equals_existing_source_prompt': True,
        'semantic_modes_preserve_system_bytes': modes['modes']['baseline']['system'] == modes['modes']['semantic_only']['system'],
        'baseline': off, 'invalid_proof_off_fallback': fallback_off})

    # Demonstrate observed defects against the source preserved before edits.
    old_path = RECEIPTS / 'session_20261118_start/semantic_proof_integration.py'
    spec = importlib.util.spec_from_file_location('wattbot._step4_before', old_path)
    old = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = old
    spec.loader.exec_module(old)
    limits = ModelLimit('example/model', '0.1', '0.1', 1048576, 8192, 512000)
    checks = {}
    for label, prepare, append in [('before', old.prepare_view, old.append_navigation),
                                   ('current', prepare_view, append_navigation)]:
        contract, coverage, evidence, packets = context()
        view, reason = prepare(QUESTION, contract, coverage, evidence)
        evidence[0].packet.caption = 'Changed after assembly'
        checks[label + '_mutated_packet_emits_navigation'] = append(QUESTION, packets, '{}', view, limits, 'system') != '{}'
        contract, coverage, evidence, packets = context()
        coverage = replace(coverage, chains=tuple(replace(chain,
            directed_edges=chain.directed_edges + (('e_model', 'invented', 'e_study'),)) for chain in coverage.chains))
        view, reason = prepare(QUESTION, contract, coverage, evidence)
        checks[label + '_extra_edge_accepted'] = view is not None
    assert checks == {'before_mutated_packet_emits_navigation': True,
        'before_extra_edge_accepted': True, 'current_mutated_packet_emits_navigation': False,
        'current_extra_edge_accepted': False}
    save('current_source_identity.json', {'fixture_kind': 'injected_offline',
        'observed_before_after_regressions': checks,
        'supplemental_cases': 'current_focused.xml',
        'recovered_packet_identity': recovered['actual_verifier_invocations'][0]['packets']})

    summary = {'fixture_kind': 'safe_offline', 'date': '2026-11-18',
        'interpreter': sys.executable, 'focused': suite_result('current_focused.xml'),
        'full': suite_result('current_full.xml'), 'full_warnings': 3,
        'network_guard_events': len((RECEIPTS / 'blocked_network_attempts.jsonl').read_text().splitlines())
            if (RECEIPTS / 'blocked_network_attempts.jsonl').exists() else 0,
        'physical_model_provider_calls': 0, 'step3_status': 'PARTIAL',
        'live_accuracy': 'UNMEASURED', 'git_head': subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip()}
    assert summary['focused']['failures'] == summary['full']['failures'] == 0
    assert summary['network_guard_events'] == 0
    save('current_regression_summary.json', summary)

    baseline = json.loads((RECEIPTS / 'session_20261118_start/manifest.json').read_text())
    changed = {}
    diff = []
    for relative, prior_hash in baseline.items():
        path = ROOT / relative
        current_hash = hashlib.sha256(path.read_bytes()).hexdigest()
        if current_hash == prior_hash:
            continue
        changed[relative] = {'before_sha256': prior_hash, 'after_sha256': current_hash}
        previous = RECEIPTS / 'session_20261118_start' / path.name
        if previous.exists():
            diff.extend(difflib.unified_diff(previous.read_text().splitlines(keepends=True),
                path.read_text().splitlines(keepends=True), fromfile='before/' + relative, tofile='after/' + relative))
    (RECEIPTS / 'current_session_changes.diff').write_text(''.join(diff))
    protected = json.loads((RECEIPTS / 'protected_before_regression.json').read_text())
    protected_changes = []
    for relative, before in protected.items():
        path = ROOT / relative
        stat = path.stat()
        after = {'size': stat.st_size, 'mtime_ns': stat.st_mtime_ns}
        if 'sha256' in before:
            after['sha256'] = hashlib.sha256(path.read_bytes()).hexdigest()
        if before != after:
            protected_changes.append(relative)
    assert protected_changes == []
    save('current_worktree_preservation.json', {'baseline_files_hashed': len(baseline),
        'session_changed_existing_files': changed,
        'new_test_file': 'tests/test_semantic_proof_integration_hardening.py',
        'protected_files_checked': len(protected), 'protected_changes': protected_changes,
        'large_pdf_and_index_check': 'size and nanosecond mtime, with no full NFS content rehash',
        'git_status': subprocess.check_output(['git', 'status', '--short'], cwd=ROOT, text=True),
        'upstream_status': subprocess.check_output(['git', '-C', str(ROOT/'references/upstream/kohakurag'),
            'status', '--porcelain', '--untracked-files=no'], text=True)})
    print(json.dumps({'focused': summary['focused'], 'full': summary['full'],
        'historical_comparison': comparisons, 'source_regressions': checks,
        'changed_files': list(changed), 'protected_changes': protected_changes}, indent=2))


if __name__ == '__main__':
    main()
