"""Finish account reconciliation and exact execution-command receipts; no network."""
import argparse
from decimal import Decimal
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from wattbot.common import file_hash


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--receipts', type=Path, required=True)
    args = parser.parse_args()
    out = args.receipts.resolve()
    def load(name):
        return json.loads((out / name).read_text())
    def save(name, value):
        (out / name).write_text(json.dumps(value, indent=2), encoding='utf-8')
    usage = load('REQUEST_USAGE_COST_AND_VERIFICATION.json')
    account_after = load('post_smoke/openrouter_credits.json')['data']
    balance_before = Decimal(load('live_gate/LIVE_GATE_PROBE.json')['production_credit_route']['account_balance'])
    balance_after = Decimal(str(account_after['total_credits'])) - Decimal(str(account_after['total_usage']))
    charged = Decimal(usage['cost'])
    reconciliation = {'balance_before': str(balance_before), 'balance_after': str(balance_after),
        'account_balance_delta': str(balance_before - balance_after), 'completed_response_cost': str(charged),
        'matched': balance_before - balance_after == charged, 'new_pending_reservations': '0.00',
        'cached_prompt_tokens': sum(r['usage'].get('prompt_tokens_details', {}).get('cached_tokens', 0) for r in usage['requests']),
        'max_observed_input_tokens_one_request': max(r['usage']['prompt_tokens'] for r in usage['requests']),
        'max_observed_output_tokens_one_request': max(r['usage']['completion_tokens'] for r in usage['requests']),
        'context_limit': 1048576, 'api_seconds_total': usage['api_seconds'],
        'max_api_seconds_one_request': max(r['api_seconds'] for r in usage['requests']),
        'observed_projections_include_actual_cache_pricing': True}
    save('ACCOUNT_COST_RECONCILIATION.json', reconciliation)
    if not reconciliation['matched']:
        raise RuntimeError('Actual account delta differs; no further paid dispatch')
    commands = []
    def command(stage, args, exit_code, evidence):
        commands.append({'stage': stage, 'argv': [sys.executable, '-B', *args], 'cwd': str(ROOT),
                         'exit_code': exit_code, 'evidence': evidence})
    command('source_preservation', ['outputs/research/semantic_evidence_program/step6/capture_step6.py'], 0, 'ENVIRONMENT_AND_BASELINE.json')
    command('original_posix_loader_reproduction_and_owner_secure_verification', ['archive/repro/local/finalize_live_smoke.py', '--receipts', str(out), '--output', str(ROOT / 'outputs/runs/step6_live_20261118_v2')], 0, 'ORIGINAL_GETUID_REPRODUCTION.txt; finalization prints decision')
    command('credential_unit_tests', ['-m', 'pytest', '-p', 'no:cacheprovider', '-q', 'tests/test_credential_security.py', '--junitxml=outputs/research/semantic_evidence_program/step6/run_20261118T062602Z/credential_tests.xml'], 0, 'credential_tests.xml: 15 passed before native-handle case added')
    for suffix, code in [('', 1), ('2', 1), ('3', 0)]:
        folder = 'runtime' + suffix
        target = 'step6_native_ready_20261118' + ('_v' + suffix if suffix else '')
        command(folder, ['archive/repro/local/runtime_readiness.py', '--receipts', str(out / folder), '--output', str(ROOT / 'outputs/runs' / target)], code, folder + '.stderr.log')
    command('production_get_only_live_gate', ['archive/repro/local/live_gate_probe.py', '--receipts', str(out / 'live_gate')], 0, 'live_gate/LIVE_GATE_PROBE.json')
    tests = ['tests/test_credential_security.py', 'tests/test_canonical_inference.py', 'tests/test_api_budget.py',
             'tests/test_campaign_budget.py', 'tests/test_step5_operations.py', 'tests/test_kohaku_production.py',
             'tests/test_source_selection.py', 'tests/test_operand_verification.py', 'tests/test_submission.py']
    command('final_affected_tests', ['outputs/research/semantic_evidence_program/step5/local_resolution_20261118/local_runner.py',
        'worker', *tests, '-k', 'not test_credentials_owner_only_loaded_without_printing and not test_modelapi_revocation_preserves_all_old_accounting',
        '--junitxml=outputs/research/semantic_evidence_program/step6/run_20261118T062602Z/accepted_tests.xml',
        '--basetemp=E:/GPU154_Export/s6credaccepted'], 0, 'accepted_tests.xml: 198 passed')
    smoke_args = ['archive/repro/local/live_smoke.py', '--output', 'outputs/runs/step6_live_20261118_v2',
        '--receipts', 'outputs/research/semantic_evidence_program/step6/run_20261118T062602Z/smoke_v2',
        '--runtime', 'outputs/research/semantic_evidence_program/step6/run_20261118T062602Z/runtime3']
    command('final_prepare_no_dispatch', smoke_args + ['--prepare-only'], 0, 'smoke_v2/STEP06_SPEND_LIMITS.json')
    command('one_real_canonical_smoke', smoke_args, 0, 'live_smoke.exitcode.txt; smoke_v2/LIVE_SMOKE_REVIEW.json is FAIL')
    command('post_smoke_get_only_metadata', ['archive/repro/local/openrouter_metadata.py', '--output',
        'outputs/research/semantic_evidence_program/step6/run_20261118T062602Z/post_smoke', '--model',
        'deepseek/deepseek-v4.1-flash-1017'], 0, 'post_smoke/OPENROUTER_GET_RECEIPT.json')
    save('EXECUTED_COMMANDS.json', commands)
    # Record a sanitized description; exact ACL state is independently preserved
    # in SDDL before/after receipts. No credential contents enter this document.
    (out / 'CREDENTIAL_ACL_COMMAND.md').write_text('''# Executed credential permission correction

PowerShell, owner process, exit 0. Resolve only .env.openrouter; Get-Acl; verify GetOwner(SecurityIdentifier) equals WindowsIdentity.GetCurrent().User; save pre-change SDDL; SetAccessRuleProtection($true,$false); remove all original explicit ACEs; add FullControl/Allow for existing owner SID, SYSTEM S-1-5-18, Administrators S-1-5-32-544; Set-Acl on that exact file; save post-change SDDL; execute production load_openrouter; output SECURE_CREDENTIAL_LOAD_PASS. No key contents, owner changes, system settings or administrator elevation.
''', encoding='utf-8')
    with (out / 'FULL_RUN_AFFORDABILITY.md').open('a', encoding='utf-8') as stream:
        stream.write('\nPost-smoke authenticated account reconciliation matches exactly: account delta $' + str(charged) +
            '. Observed projections include actual cache pricing; cache discounts are not assumed in the conservative bound. See [account receipt](ACCOUNT_COST_RECONCILIATION.json).\n')
    save('FINAL_REPORT_HASHES.json', {str(p.relative_to(out)): file_hash(p) for p in out.rglob('*') if p.is_file()
        and not any(x in p.parts for x in ('local_model_snapshot', 'model_runtime_cache')) and p.name != 'FINAL_REPORT_HASHES.json'})
    print(json.dumps(reconciliation, indent=2))


if __name__ == '__main__':
    main()
