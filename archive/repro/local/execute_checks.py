"""Run and receipt real offline checks, with bounded subprocesses and no keys."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[3]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--receipts', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--metadata', type=Path)
    args = parser.parse_args()
    receipts = args.receipts.resolve()
    receipts.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1', HF_HUB_OFFLINE='1', TRANSFORMERS_OFFLINE='1',
               PYTEST_DISABLE_PLUGIN_AUTOLOAD='1')
    env.pop('OPENROUTER_API_KEY', None)
    env.pop('OPENAI_API_KEY', None)
    commands = []
    def run(name, arguments, timeout=120):
        command = [sys.executable, '-B', *arguments]
        start = time.monotonic()
        try:
            result = subprocess.run(command, cwd=ROOT, env=env, capture_output=True, timeout=timeout)
            code, stdout, stderr = result.returncode, result.stdout, result.stderr
        except subprocess.TimeoutExpired as exc:
            code, stdout, stderr = 124, exc.stdout or b'', exc.stderr or b''
        (receipts / (name + '.stdout.log')).write_bytes(stdout)
        (receipts / (name + '.stderr.log')).write_bytes(stderr)
        record = {'argv': command, 'cwd': str(ROOT), 'exit_code': code, 'seconds': time.monotonic() - start,
                  'stdout': name + '.stdout.log', 'stderr': name + '.stderr.log'}
        commands.append(record)
        (receipts / 'REPAIR_EXECUTED_COMMANDS.json').write_text(json.dumps(commands, indent=2), encoding='utf-8')
        print(json.dumps({'name': name, **record}), flush=True)
        if code:
            print((stdout + stderr).decode(errors='replace')[-3000:], flush=True)
        return code
    run('pip_check', ['-m', 'pip', 'check'])
    for action in ('prepare', 'verify-loader', 'dry-run'):
        run('final_' + action, ['archive/repro/local/canonical_offline.py', action, '--output', str(args.output.resolve()),
                               '--receipts', str(receipts)])
    runner = 'outputs/research/semantic_evidence_program/step5/local_resolution_20261118/local_runner.py'
    tests = ['tests/test_local_offline_adapter.py', 'tests/test_canonical_inference.py',
             'tests/test_api_budget.py', 'tests/test_campaign_budget.py', 'tests/test_step5_operations.py',
             'tests/test_kohaku_production.py', 'tests/test_source_selection.py',
             'tests/test_operand_verification.py', 'tests/test_submission.py',
             'tests/test_semantic_proof_integration.py', 'tests/test_semantic_proof_integration_hardening.py',
             'tests/test_step5_scientific_acceptance.py', 'tests/test_production_environment.py']
    run('focused_safety_tests', [runner, 'worker', *tests, '--junitxml=' + str(receipts / 'focused_safety_tests.xml'),
                               '--basetemp=' + str(ROOT.parent / 's6repair_tests')], 180)
    run('catalog_forecast', ['archive/repro/local/budget_catalog.py', '--receipts', str((args.metadata or args.receipts).resolve())])
    return 0 if all(c['exit_code'] == 0 for c in commands) else 1


if __name__ == '__main__':
    raise SystemExit(main())
