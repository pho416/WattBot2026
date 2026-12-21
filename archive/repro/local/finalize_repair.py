"""Record repair outcomes and verify original source/history preservation."""
import argparse
from datetime import datetime, timezone
from decimal import Decimal
import importlib.metadata as metadata
import json
from pathlib import Path
import subprocess
import sys
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from wattbot.common import file_hash


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--receipts', type=Path, required=True)
    args = parser.parse_args()
    out = args.receipts.resolve()
    def load(name):
        return json.loads((out / name).read_text(encoding='utf-8'))
    def save(name, value):
        (out / name).write_text(json.dumps(value, indent=2), encoding='utf-8')
    def report(name, text):
        (out / name).write_text(text.strip() + '\n', encoding='utf-8')
    baseline = load('ENVIRONMENT_AND_BASELINE.json')
    originals = load('SOURCE_CONFIG_BASELINE.json')
    history = load('HISTORY_BASELINE.json')
    protected = load('PROTECTED_BASELINE.json')
    journals = load('HISTORICAL_BUDGET_JOURNALS.json')
    comparison = {'source_files': len(originals),
        'source_changed': [p for p, h in originals.items() if file_hash(ROOT / p) != h],
        'history_files': len(history), 'history_changed': [p for p, h in history.items() if file_hash(ROOT / p) != h],
        'protected_files': len(protected), 'protected_changed': [p['path'] for p in protected if file_hash(Path(p['path'])) != p['sha256']],
        'historical_budget_journals': len(journals), 'journal_changed': [j['path'] for j in journals if file_hash(Path(j['path'])) != j['sha256']]}
    prior = ROOT / 'outputs/research/semantic_evidence_program/step6/run_20261118T034439Z'
    prior_hashes = json.loads((prior / 'ARTIFACT_HASHES.json').read_text())
    comparison['previous_step6_artifacts_changed'] = [p for p, h in prior_hashes.items() if file_hash(prior / p) != h]
    comparison['passed'] = all(not comparison[k] for k in ('source_changed', 'history_changed', 'protected_changed', 'journal_changed', 'previous_step6_artifacts_changed'))
    save('FINAL_REPAIR_PRESERVATION.json', comparison)
    installations = []
    for name in ('pip_kohakuvault_report.json', 'pip_runtime_report.json'):
        for pkg in load(name)['install']:
            package = pkg['metadata']['name']
            dist = metadata.distribution(package)
            installations.append({'name': package, 'version': dist.version,
                'installed_location': str(dist.locate_file('')), 'download': pkg['download_info'],
                'requested': pkg['requested'], 'report': name})
    save('INSTALLED_DEPENDENCIES_AND_PROVENANCE.json', installations)
    command_prefix = [sys.executable, '-m', 'pip', 'install', '--index-url', 'https://pypi.org/simple']
    save('INSTALLATION_COMMANDS.json', [
        {'argv': command_prefix + ['kohakuvault==1.1.0', '--report', str(out / 'pip_kohakuvault_report.json'), '--log', str(out / 'pip_kohakuvault.log')], 'exit_code': 0},
        {'argv': command_prefix + ['--extra-index-url', 'https://download.pytorch.org/whl/cpu', 'torch==2.9.1+cpu', 'transformers==4.57.6', 'sentence-transformers==5.1.2', 'faiss-cpu==1.13.2', 'openai==2.29.0', 'einops==0.8.2', '--report', str(out / 'pip_runtime_report.json'), '--log', str(out / 'pip_runtime.log')], 'exit_code': 0}])
    paths = {str(p.relative_to(ROOT)): file_hash(p) for p in (ROOT / 'repro/local').glob('*') if p.is_file()}
    paths['tests/test_local_offline_adapter.py'] = file_hash(ROOT / 'tests/test_local_offline_adapter.py')
    save('NEW_LOCAL_FILES_MANIFEST.json', paths)
    budget = load('CURRENT_PRICING_BUDGET_FORECAST.json')
    wafer = next(r for r in budget['verified_current_routes'] if r['unchanged_production_route'])
    qwen = next(r for r in budget['verified_alternative_endpoints_with_conservative_tiers'] if r['id'] == 'qwen/qwen3.7-flash')
    ling = next(r for r in budget['verified_alternative_endpoints_with_conservative_tiers'] if r['id'] == 'inclusionai/ling-3.2-flash:free')
    before = load('openrouter_credits.json')['data']
    after = load('metadata_recheck/openrouter_credits.json')['data']
    if before['total_usage'] != after['total_usage']:
        raise RuntimeError('Unexpected OpenRouter usage change; do not claim zero new account usage')
    final_commands = load('final_verification/REPAIR_EXECUTED_COMMANDS.json')
    xml = ET.parse(out / 'final_verification/focused_safety_tests.xml')
    suites = list(xml.getroot().iter('testsuite'))
    tests = sum(int(s.attrib.get('tests', 0)) for s in suites)
    failures = sum(int(s.attrib.get('failures', 0)) + int(s.attrib.get('errors', 0)) for s in suites)
    if failures or any(c['exit_code'] for c in final_commands) or not comparison['passed']:
        raise RuntimeError('Final validation did not pass')
    full = Decimal(wafer['full']['strict_cost_upper_bound'])
    smoke = Decimal(wafer['smoke']['strict_cost_upper_bound'])
    max_pilot = int((Decimal('2.50') - smoke) / (full / 317))
    decision = {'offline_preflight': 'PREFLIGHT_PASS', 'offline_scope': 'No embedding weights loaded or native model inference; native_retrieval=False in canonical_dry_run.',
        'full_run': 'FULL_RUN_NOT_AFFORDABLE', 'live_dispatch_readiness': 'BLOCKED_BY_PLATFORM',
        'live_blocker': 'Actual load_openrouter fails at os.getuid on Windows; local offline adapter deliberately does not replace credential ownership or live budget gates.',
        'source_head': baseline['head'], 'source_config_digest_before': baseline['source_config_digest'],
        'production_source_changes': [], 'focused_tests_passed': tests,
        'native_loader': 'PASS', 'native_database_vectors': 91339, 'native_database_dimensions': 1024,
        'api_key_acceptance': 'HTTP_200', 'catalog_and_endpoints': 'HTTP_200',
        'physical_provider_calls': 0, 'actual_new_spend_usd': '0.00', 'new_reserved_spend_usd': '0.00',
        'new_spend_cap_usd': '3.00', 'remaining_authorization_usd': '3.00',
        'account_usage_before': before['total_usage'], 'account_usage_after': after['total_usage'],
        'account_credit_balance_at_get': str(Decimal(str(after['total_credits'])) - Decimal(str(after['total_usage']))),
        'current_wafer_full_upper_bound_usd': str(full), 'current_wafer_smoke_upper_bound_usd': str(smoke),
        'full_plus_smoke_plus_050_reserve_usd': str(full + smoke + Decimal('.50')),
        'maximum_pilot_questions_after_smoke_and_050_reserve': max_pilot,
        'small_paid_smoke_safe_to_start_now': False, 'paid_actions_authorized_in_this_task': False,
        'step3': 'PARTIAL', 'step5': 'BLOCKED_BY_TEST_INFRASTRUCTURE',
        'completed_at': datetime.now(timezone.utc).isoformat()}
    save('REPAIR_ACCEPTANCE.json', decision)
    report('REPAIR_RESULTS.md', f'''# STEP06 local environment repair

**Offline preflight: PREFLIGHT_PASS. Full campaign: FULL_RUN_NOT_AFFORDABLE. Paid-path readiness: BLOCKED_BY_PLATFORM.**

## Environment and preservation

Windows build 22621, PowerShell 5.1, repository E:/GPU154_Export/WattBot2026, main at {baseline['head']} plus the preserved uncommitted STEP05 corrections. Interpreter {sys.executable}, Python {sys.version.split()[0]}. The existing .step5-local-env venv inherits read access to base Conda packages; all newly installed distributions are in the project venv. No unrelated environment was modified. [Baseline](ENVIRONMENT_AND_BASELINE.json), [source archive](source_and_tests_before.zip), [final preservation](FINAL_REPAIR_PRESERVATION.json).

All {comparison['source_files']} preexisting source/config files, {comparison['protected_files']} protected identities, {comparison['history_files']} historical files and {comparison['historical_budget_journals']} budget journals are unchanged. The preceding STEP06 report's artifact hashes also match. No reset/clean/stash/commit/push; no changes to Score.py, original PDFs, original indexes or pinned upstream source. STEP03 remains PARTIAL; STEP05 remains BLOCKED_BY_TEST_INFRASTRUCTURE.

## Dependencies installed

Core: kohakuvault 1.1.0, torch 2.9.1+cpu, transformers 4.57.6, sentence-transformers 5.1.2, faiss-cpu 1.13.2, openai 2.29.0, einops 0.8.2. These are the existing documented pins. {len(installations)} distributions installed including transitive dependencies. Trusted PyPI / official PyTorch CPU sources and exact wheel hashes, versions and installed locations are in [provenance](INSTALLED_DEPENDENCIES_AND_PROVENANCE.json). [Install commands](INSTALLATION_COMMANDS.json) both exited 0; pip check exited 0. Initial package-install tool failed without diagnostics; the authorized terminal pip install succeeded. No global install, pin change, model-weight download, dataset/index download, rebuild or native model inference.

## Exact path failure and adapter

The original official command was `python -B -m wattbot inference prepare --profile semantic_step4 --cohort smoke --output <fresh canonical run>`. It failed at src/wattbot/native/submission_run.py:486, `read(Path(historical['policy']))`, with FileNotFoundError for /mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026/outputs/research/linux_migration_20261115/source_native_integration/production_selection.json. This is an experiment policy file, not a Python executable or absent corpus.

The real local policy is outputs/research/linux_migration_20261115/source_native_integration/production_selection.json under the verified repository. The new archive/repro/local/runtime.json defines root-relative locations. archive/repro/local/canonical_offline.py maps only the exact old repository/helper prefixes, with traversal rejection and existence checks. It creates a NEW local policy copy and an exact-byte copy of the existing candidate profile, leaving originals unchanged.

The adapter's sole scoped hook is the canonical runner's configuration provider, canonical_profile. It invokes the original validator on every load and calls the unchanged canonical_main/canonical_prepare/canonical_load/canonical_dry_run functions. It changes no scientific function, retrieval parameter, verifier, feature flag, model/provider route, decoding parameter or budget policy. The candidate profile is unchanged from the default authoritative CLI; no semantic_step4 experimental features are activated. No shared production source was edited.

[Path-only structural comparison and exact profile hashes](final_verification/local_config/PATH_ONLY_EQUIVALENCE.json) prove all changes in the copied policy are machine paths. The relocated policy's hash changes necessarily because its path strings change. canonical_prepare then pins current shared source hashes through its existing production behavior. It does not waive source verification. Generated local configuration copies are preserved in final_verification/local_config. [New files/hashes](NEW_LOCAL_FILES_MANIFEST.json).

## Actual canonical and loader results

Final canonical prepare, pinned loader check, canonical offline dry-run and pip check all exit 0. {tests} focused tests pass (no failures): configuration equality/escape protection, real answer/refine paths with injected model boundaries, source-bound proof, operand binding, citation/CSV serialization, replay-content integrity, corrupt checkpoint rejection, duplicate prevention and budget reservations/limits. [Commands](final_verification/REPAIR_EXECUTED_COMMANDS.json), [JUnit](final_verification/focused_safety_tests.xml).

Pinned Kohaku f3d27c8d24616b75508795766355632640979e5b imports using actual upstream wattbot_answer.py. Native index SHA256 3ce039bb8c166f3aa5c306135197d10b2b5dd277b651976801b20ff3e54edc14 matches the known preserved index. Original SQLite access uses mode=ro&immutable=1; the actual KVaultNodeStore constructor runs on a byte-authenticated temporary copy because its constructor writes metadata. It loads 91,339 vectors, dimension 1024. [Loader receipt](final_verification/KOHAKU_LOADER_AND_INDEX.json).

The unchanged canonical dry-run verifies all 317 historical checkpoint hashes and submission IDs/order/units/URLs/schema, recomputes three historical development proofs against their source packets, checks operand bindings and request-context bounds, and exercises checkpoint crash adoption/resume. It does not create new model answers or claim hidden accuracy. [Dry-run receipt](final_verification/CANONICAL_OFFLINE_VALIDATION.json).

Per the user's no-native-inference constraint, native_retrieval=False is explicit: no embedding model loads or runs. Current native question embedding/retrieval and real-model reasoning remain unmeasured. This is an offline preflight PASS within that scope, not a live-production certification. All external sockets and SharedBudget.call are denied by the wrapper, except literal loopback sockets needed by Windows asyncio. The model boundary injections are in the existing canonical tests. No mock native index or replacement retrieval implementation was used.

Intermediate attempts are retained: original zero-dispatch guard initially blocked Windows asyncio's internal socketpair; fixed to permit literal loopback only. A loader attempt failed during temp-copy handle cleanup; references are now released before cleanup. One newly written equality test initially failed because JSON reserialization changed profile formatting; the local profile is now copied byte-for-byte. The final fresh run validates the corrected wrapper. No original test assertion was weakened.

## OpenRouter and pricing

Existing credential accepted: authenticated /key and /credits HTTP 200. Public /models and exact model endpoints HTTP 200. Credential values were neither printed nor written; account receipts are allowlisted/sanitized. [First GET receipt](OPENROUTER_GET_RECEIPT.json), [recheck](metadata_recheck/OPENROUTER_GET_RECEIPT.json). Account usage stayed {after['total_usage']}; balance at recheck ${decision['account_credit_balance_at_get']} before historical-liability reconciliation. Zero completion requests, zero new charges/reservations; authorization remaining $3.00.

Existing primary model remains deepseek/deepseek-v4.1-flash-1017 via Wafer, context 1,048,576; current verified active endpoint input $0.036/M, output $0.50/M. Posted cached-input rate $0.01/M is not assumed in the forecast. The unchanged config retains its conservative $0.038/M input ceiling. Production forbids fallback and caps request fees at zero. Missing request-fee metadata is not invented as a verified surcharge schedule.

The existing byte-bound policy permits 520,192 input tokens/request, two native calls with output cap 4096 and two proof calls with cap 8192: maximum 1,268 full-run physical calls, 659,603,456 input-bound tokens and 7,790,592 output-bound tokens. No extra semantic stages are enabled by candidate. No transport/unknown-billing retry or fallback beyond the four-call bound is budgeted as free. Full 317 bound at current Wafer rates ${full}; three-question smoke ${smoke}; combined with $0.50 safety reserve ${decision['full_plus_smoke_plus_050_reserve_usd']}. Therefore FULL_RUN_NOT_AFFORDABLE. Using unchanged historical price ceilings gives $28.960227328 for full only. These are worst-case authorization bounds, not predictions of actual mean token use.

Metadata alternatives (not selected or scientifically validated): qwen/qwen3.7-flash via Alibaba has 1,000,000 context and advertised base $0.03/$0.13 per M, but long-context tiers rise to $0.20/$0.80; worst-tier full bound ${qwen['full_upper_bound_usd']}. The cheap base-price projection cannot authorize long requests. inclusionai/ling-3.2-flash:free via Ant Digital advertises 1,048,576 context, JSON/temperature/max_tokens support and $0/$0 tokens, but quota, serving reliability and source-grounded scientific quality are unvalidated. A free catalog price does not establish a reliable complete campaign. Dynamic negative-price router sentinels, batch-only choices and non-text-output models are excluded from candidates. [Full metadata-based budget record](CURRENT_PRICING_BUDGET_FORECAST.json).

The reasonable affordable next research option is a separately authorized small paired development pilot using the existing model, preserving all proof/operand/citation gates. Current bounds allow at most {max_pilot} pilot questions after the three-question smoke and $0.50 reserve. No full-run claim can be made for that pilot. Tighter bounds require measurement and separate validation, not reduced source evidence standards.

## Remaining blockers and stop

Actual production load_openrouter was probed independently: exit 1, AttributeError at os.getuid on Windows. The key is valid; the POSIX credential ownership guard is the remaining live-path platform limitation. The local adapter deliberately does not substitute or bypass credential ownership, live route checks, account-liability reconciliation, or actual dispatch-budget certification. [Failure trace](credential_loader_probe.stderr.txt).

The actual canonical paid preflight/run is NOT authorized or certified by this task. A small three-question smoke fits the isolated $0.30 allocation mathematically, but is **not safe to start now**: paid inference is explicitly out of scope, live credential handling is blocked, and the requested complete campaign does not fit $3. No real smoke, full inference, Kaggle submission or model switch occurred. No Linux regression PASS is claimed.
''')
    report('SESSION_HANDOFF_REPAIR.md', '''# Local STEP06 repair handoff

Read [repair results](REPAIR_RESULTS.md) and [machine decision](REPAIR_ACCEPTANCE.json). Stop is intentional: zero paid requests and no submission. Offline checks pass; full run is unaffordable and live credential loading remains Windows-incompatible.

Use the existing project venv. The final canonical output is outputs/runs/step6_local_repair_20261118_smoke_v2. Local-only config/adapter lives in repro/local. Exact commands are in final_verification/REPAIR_EXECUTED_COMMANDS.json; generated path-only config and proof are in final_verification/local_config. The wrapper supports only prepare, verify-loader and dry-run; it cannot run paid actions. It does not replace scientific logic. Do not use an old failed-run protocol or overwrite historical receipts.

Before any separately authorized real smoke, resolve the real POSIX credential loader on Windows with equivalent ownership/ACL safety or use a working Linux runtime, revalidate the live shared budget/route/account-liability path, and establish an affordable full campaign or obtain explicit authorization for a smaller pilot. Do not silently change model/routing, prompt bounds, source validation or the $3 cap. Current full conservative bound is over $27 at live prices; free alternatives lack scientific/operational validation. No native question embedding/retrieval inference was executed in this repair task.

Preserve all original source modifications, local files, source backup, historical protocols and journals. STEP03 PARTIAL and STEP05 BLOCKED_BY_TEST_INFRASTRUCTURE remain. No OS settings/admin changes, protected-data/index changes, reset/clean/stash/commit/push or model weight downloads occurred.
''')
    save('ADDITIONAL_COMMAND_RECEIPTS.json', [
        {'description': 'Final orchestration', 'argv': [sys.executable, '-B', 'archive/repro/local/execute_checks.py', '--receipts', str(out / 'final_verification'), '--output', str(ROOT / 'outputs/runs/step6_local_repair_20261118_smoke_v2'), '--metadata', str(out)], 'exit_code': 0},
        {'description': 'Production credential-loader probe; no network or paid dispatch', 'argv': [sys.executable, '-B', '-c', 'from pathlib import Path; from wattbot.generation.openrouter_resume import load_openrouter; load_openrouter(Path.cwd()); print(bool(__import__("os").environ.get("OPENROUTER_API_KEY")))'], 'exit_code': 1},
        {'description': 'Initial authenticated metadata verification', 'argv': [sys.executable, '-B', 'archive/repro/local/openrouter_metadata.py', '--output', str(out), '--model', 'deepseek/deepseek-v4.1-flash-1017'], 'exit_code': 0},
        {'description': 'GET-only account recheck and alternative endpoint metadata', 'argv': [sys.executable, '-B', 'archive/repro/local/openrouter_metadata.py', '--output', str(out / 'metadata_recheck'), '--model', 'qwen/qwen3.7-flash', '--model', 'inclusionai/ling-3.2-flash:free'], 'exit_code': 0}])
    status = subprocess.run(['git', 'status', '--short'], cwd=ROOT, capture_output=True)
    (out / 'final_repair_git_status.txt').write_bytes(status.stdout)
    save('REPAIR_ARTIFACT_HASHES.json', {str(p.relative_to(out)): file_hash(p) for p in out.rglob('*') if p.is_file() and p.name != 'REPAIR_ARTIFACT_HASHES.json'})
    print(json.dumps(decision, indent=2))


if __name__ == '__main__':
    main()
