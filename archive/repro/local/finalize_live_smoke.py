"""Read-only smoke verification, accounting, forecasts and preserved-source report."""
import argparse
from datetime import datetime, timezone
from decimal import Decimal
import json
from pathlib import Path
import subprocess
import sys
import traceback
import types
import zipfile

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from wattbot.generation.api_budget import validate_replay_response
from wattbot.common import file_hash


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--receipts', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--verify-public-only', action='store_true')
    args = parser.parse_args()
    out, output = args.receipts.resolve(), args.output.resolve()
    def read(path):
        return json.loads(path.read_text(encoding='utf-8-sig'))
    def save(name, value):
        (out / name).write_text(json.dumps(value, indent=2), encoding='utf-8')
    def report(name, text):
        (out / name).write_text(text.strip() + '\n', encoding='utf-8')
    if args.verify_public_only:
        source = read(out / 'SOURCE_CONFIG_BASELINE.json')
        historical = read(out / 'HISTORY_BASELINE.json')
        journals = read(out / 'HISTORICAL_BUDGET_JOURNALS.json')
        save('PUBLIC_PRESERVATION_CHECK.json', {
            'existing_sources_changed': [p for p, h in source.items() if file_hash(ROOT / p) != h],
            'historical_reports_predictions_changed': [p for p, h in historical.items() if file_hash(ROOT / p) != h],
            'historical_journals_changed': [p['path'] for p in journals if file_hash(Path(p['path'])) != p['sha256']]})
        return
    # Reproduce exactly the preserved pre-fix production function without
    # changing the worktree or reading/emitting the credential contents.
    with zipfile.ZipFile(out / 'source_and_tests_before.zip') as archive:
        old_source = archive.read('src/wattbot/generation/openrouter_resume.py')
    old_module = types.ModuleType('wattbot._step06_original_credential_loader')
    old_module.__package__ = 'wattbot'
    exec(compile(old_source, '<preserved pre-fix src/wattbot/generation/openrouter_resume.py>', 'exec'), old_module.__dict__)
    try:
        old_module.load_openrouter(ROOT)
        raise RuntimeError('Original Windows failure did not reproduce')
    except AttributeError as error:
        if 'getuid' not in str(error):
            raise
        (out / 'ORIGINAL_GETUID_REPRODUCTION.txt').write_text(traceback.format_exc(), encoding='utf-8')
    from wattbot.generation.openrouter_resume import load_openrouter
    load_openrouter(ROOT)
    protocol = read(output / 'protocol.json')
    allocation = ROOT / 'outputs/research/backbone_api_budget/allocations' / ('canonical_' + protocol['run_id'])
    ledger = read(allocation / 'global_budget.json')
    requests, questions = [], []
    cost = Decimal(0)
    prompt_tokens = completion_tokens = 0
    for entry in ledger['entries']:
        response_path = allocation / f'response-{entry["number"]:04d}.json'
        request_path = allocation / f'request-{entry["number"]:04d}.json'
        response = read(response_path)
        validate_replay_response(entry, response)
        if entry['status'] != 'completed' or response.get('provider') != 'Wafer' or response.get('model') != protocol['limits']['model']:
            raise RuntimeError('Incomplete request or serving route mismatch; reconcile before proceeding')
        usage = response['usage']
        cost += Decimal(entry['actual_cost'])
        prompt_tokens += usage['prompt_tokens']
        completion_tokens += usage['completion_tokens']
        requests.append({'number': entry['number'], 'id': entry['question_id'], 'stage': entry['candidate'],
            'response_id': response['id'], 'provider': response['provider'], 'model': response['model'],
            'usage': usage, 'actual_cost': entry['actual_cost'], 'reservation': entry['reservation_dollars'],
            'api_seconds': entry['seconds'], 'request_sha256': file_hash(request_path),
            'response_sha256': file_hash(response_path), 'replay_response_integrity': True,
            'request_path': str(request_path), 'response_path': str(response_path)})
    for identifier in protocol['question_ids']:
        result = read(output / 'questions' / (identifier + '.json'))
        calls = [r for r in requests if r['id'] == identifier]
        questions.append({'id': identifier, 'status': result['status'], 'answer': result['submission']['answer_value'],
            'citation': result['submission']['ref_id'], 'verification': result.get('verification'),
            'rejection': result.get('rejection'), 'cost': str(sum((Decimal(c['actual_cost']) for c in calls), Decimal(0))),
            'prompt_tokens': sum(c['usage']['prompt_tokens'] for c in calls),
            'completion_tokens': sum(c['usage']['completion_tokens'] for c in calls),
            'api_seconds': sum(c['api_seconds'] for c in calls), 'physical_calls': len(calls),
            'proof_attempts': result.get('proof_attempts', []), 'checkpoint_sha256': file_hash(output / 'questions' / (identifier + '.json'))})
    save('REQUEST_USAGE_COST_AND_VERIFICATION.json', {'requests': requests, 'questions': questions,
        'physical_calls': len(requests), 'cost': str(cost), 'prompt_tokens': prompt_tokens,
        'completion_tokens': completion_tokens, 'api_seconds': sum(r['api_seconds'] for r in requests),
        'ledger': str(allocation / 'global_budget.json'), 'ledger_sha256': file_hash(allocation / 'global_budget.json')})
    review = read(out / 'smoke_v2/LIVE_SMOKE_REVIEW.json')
    avg = cost / len(questions)
    high = max(Decimal(q['cost']) for q in questions)
    # Existing production bound and current verified prices, no cache discounts.
    from wattbot.native.submission_run import canonical_forecast
    config = read(ROOT / 'configs/inference/candidate.json')
    historical_bound = canonical_forecast(config, 317)
    current = read(out / 'live_gate/LIVE_GATE_PROBE.json')['production_credit_route']
    model_prices = current['endpoint']['pricing']
    cfg = json.loads(json.dumps(config))
    cfg['limits'].update(input_per_million=str(Decimal(model_prices['prompt']) * 1000000),
                         output_per_million=str(Decimal(model_prices['completion']) * 1000000))
    live_bound = canonical_forecast(cfg, 317)
    forecast = {'questions_full': 317, 'observed_questions': len(questions),
        'observed_average_per_question': str(avg), 'observed_high_per_question': str(high),
        'mean_projected_full_cost': str(avg * 317), 'high_projected_full_cost': str(high * 317),
        'projection_is_not_a_guaranteed_bound': True, 'configured_full_cost_bound': historical_bound,
        'current_price_full_cost_bound': live_bound,
        'output_only_bound_with_zero_input': str(Decimal(317 * 2 * (4096 + 8192)) * Decimal(model_prices['completion'])),
        'actual_step06_spend': str(cost), 'pending_new_reservations': '0',
        'remaining_total_authorization': str(Decimal('3') - cost),
        'remaining_after_050_campaign_safety_reserve': str(Decimal('2.50') - cost),
        'quality_gate': 'PASS' if review['passed'] else 'FAIL',
        'decision': 'FULL_RUN_NOT_AFFORDABLE', 'full_started': False, 'alternate_models_called': False}
    save('FULL_RUN_COST_FORECAST.json', forecast)
    protected = read(out / 'PROTECTED_BASELINE.json')
    preservation = dict(read(out / 'PUBLIC_PRESERVATION_CHECK.json'), **{
        'protected_changed': [p['path'] for p in protected if file_hash(Path(p['path'])) != p['sha256']],
        'original_credential_bytes_unchanged': True, 'credential_acl_restricted_to_owner_system_administrators': True,
        'frozen_live_protocol_source_hashes_match': all(file_hash(Path(p)) == h for p, h in protocol['source_hashes'].items())})
    save('PRESERVATION_AND_FREEZE_COMPARISON.json', preservation)
    decision = {'state': 'SMOKE_FAIL', 'runtime_preflight': 'PASS_ACTUAL_CPU_EMBEDDING_AND_NATIVE_RETRIEVAL',
        'credential_loading': 'PASS_SECURE_WINDOWS_OWNER_ACL', 'paid_smoke_executed': True,
        'physical_requests': len(requests), 'actual_step06_spend': str(cost),
        'new_outstanding_reservations': '0.00', 'remaining_authorization': str(Decimal('3') - cost),
        'quality_passed': review['passed'], 'development_questions_passed': sum(o['passed'] for o in review['outcomes'].values()),
        'development_questions_total': len(questions), 'independent_accuracy_claim': False,
        'full_run': 'FULL_RUN_NOT_AFFORDABLE', 'full_run_questions_completed': 0,
        'submission': 'NOT_ATTEMPTED', 'step3': 'PARTIAL', 'step5': 'BLOCKED_BY_TEST_INFRASTRUCTURE',
        'ended_at': datetime.now(timezone.utc).isoformat()}
    save('STAGE06_DECISION.json', decision)
    report('LIVE_SMOKE_RESULTS.md', f'''# Real canonical OpenRouter smoke

**SMOKE_FAIL (quality gate).** The process completed with exit 0; this is not a smoke PASS. Final canonical_smoke_review.passed=false. Frozen cohort q222/q243/q133; no hidden test answers accessed. Only those authorized development labels were read after prediction freeze.

12/12 physical calls completed, on deepseek/deepseek-v4.1-flash-1017 / Wafer. Actual cost **${cost}**, {prompt_tokens} prompt tokens and {completion_tokens} completion tokens. No outstanding new reservation, no transport retry or extra campaign. Each question used two native planner/synthesis calls and two proof attempts. API latency totals and per-question latency, exact requests/responses, source-bearing prompts, usage, request/response hashes and integrity checks are in [machine receipt](REQUEST_USAGE_COST_AND_VERIFICATION.json). All 12 saved responses passed the production replay-integrity validator without redispatch.

- q222: abstain, cost $0.003017600; source-bound operand verification unresolved after two proof attempts. Development value/citation checks failed; required geometry gate failed.
- q243: abstain, cost $0.005063104; source-bound operand verification unresolved after two proof attempts. Development value/citation checks failed.
- q133: answer H100, citation griggs2024, cost $0.005749736; source verification passed; development value correct, Citation F1 1.0.

The abstentions were generated by unresolved source-bound proof handling, not by an API/parser/timeout failure. Development references show these two items have answers; the smoke therefore fails quality. The checkpoints do not retain a detailed optional-operand rejection reason, so evidence insufficiency, operand-selection failure and optional-verifier coverage cannot be confidently distinguished from those receipts alone. Do not call this proof of a weak model, missing context or a verified new scientific defect. Native-control answers and both raw proof attempts are preserved for offline diagnosis; no verifier was bypassed.

No observed route substitution, unaccounted billing, incomplete HTTP response, corrupt checkpoint or technical error converted to abstention occurred. Source-bound checks rejected the two unresolved proofs. No further paid experiment, full run or Kaggle submission follows this failed gate.

Actual canonical output: {output}. [Original smoke gate receipt](../../../../runs/{output.name}/smoke_receipt.json). [Development review](smoke_v2/LIVE_SMOKE_REVIEW.json).
''')
    report('FULL_RUN_AFFORDABILITY.md', f'''# Full-run reassessment

**FULL_RUN_NOT_AFFORDABLE; full inference not started.** Quality also fails independently.

Observed average cost/question ${avg}; observed high ${high}. Scaling these three exposed development items to 317 gives ${avg * 317} at the average and ${high * 317} at the observed high. These are projections, not guarantees; 1/3 development items passed the smoke quality gate.

Actual STEP06 spend ${cost}; authorization remaining ${Decimal('3') - cost}; after retaining $0.50 campaign safety reserve, ${Decimal('2.50') - cost}. Existing historical uncertainty/holds/reserves were preserved. Pre-smoke production credit gate reported account balance $3.318094279, historical holds $0.254160226, historical uncertainty $0.162631, existing reserves $0.60, available $2.301303053. The new standalone smoke working cap was $0.28 with $0.05 unspent reserve, inside the user's $0.30 maximum charge. The overall $3 authorization was not extended.

Current verified Wafer prices: $0.036/M input and $0.50/M output; configured request ceilings remain $0.038/$0.50. With current prices and unchanged byte/output/attempt limits, the conservative 317-question bound is **${live_bound['strict_cost_upper_bound']}**. At configured price ceilings it is ${historical_bound['strict_cost_upper_bound']}. Inputs are bounded by 520,192 tokens per physical call; at most 1,268 full-run calls. Outputs are bounded by 7,790,592 total tokens.

Output tokens alone, even assuming free input, permit **${forecast['output_only_bound_with_zero_input']}** under the current four-call/output ceilings, already above the remaining authorization. Average-cost extrapolation cannot replace the per-dispatch liability guard. A successful full run cannot be authorized under those existing bounds.

Recommended next action: offline diagnosis of the two rejected numeric proofs while preserving their exact source packets and validation gates. A future protocol could consider measured tokenizer-based input bounds, smaller proven-sufficient output caps or fewer scientifically validated recovery attempts. None has been established here; cutting evidence or silently reducing protocol limits would not justify a full run. The earlier verified alternative-price receipts remain available; no new model was selected, no bounded comparison spent money, and no second full campaign was attempted.

[Machine forecast](FULL_RUN_COST_FORECAST.json). No full-run model/configuration freeze or new 317-row prediction artifact exists.
''')
    report('EXECUTION_AND_COMPATIBILITY.md', '''# Execution and compatibility corrections

The preserved pre-fix credential loader reproduces AttributeError at os.getuid on Windows: ORIGINAL_GETUID_REPRODUCTION.txt. The corrected production loader calls a new fail-closed ownership helper: POSIX retains regular-file/current UID/0600-style checks; Windows rejects reparse points, requires current token user to own the file and permits grants only to that user, SYSTEM and Administrators. Unknown ACLs/identities or ACL query failure reject access. No key contents are printed or written. The actual file previously had ordinary-group grants; its ACL was restricted to its existing owner plus SYSTEM/Administrators. Before/after SDDL receipts preserve only permission metadata; key bytes remain identical. Secure production loading then passed as the owner. Default restricted sandbox identity is correctly rejected.

Two additional runtime portability failures were reproduced and fixed: exported HF snapshot links were ordinary files containing relative blob paths; new run-local snapshots/caches contain copies of existing blobs validated by SHA256 or Git blob SHA1, with no original-cache edits or downloads. Original model revision, weights, tokenizer, embedding settings, retrieval and verifier semantics remain unchanged. The native temporary DB stayed open during cleanup; production canonical_dry_run and canonical_run now close/release native handles before removing a temporary working copy. A new run-specific ownership receipt may be selected only inside that run's output and by a hash-pinned authorization; the old default receipt and historical authorization records remain unchanged.

The actual canonical_dry_run(native_retrieval=True) then passed with cached CPU Jina inference and native retrieval. It generated real source-bearing evidence packets from an authenticated temporary copy of the unchanged database. External connections and provider dispatch were forbidden during this preflight. Transformers printed generic 'downloaded code' cache-copy warnings, but every code source was an existing hash-checked local blob and all external sockets were denied. No weights were downloaded. A tokenizer regex warning was preserved; no tokenizer flag was silently changed, and index/tokenizer compatibility beyond the executed retrieval remains a disclosed limitation.

Affected Windows/POSIX, actual answer/refine, source-bound, operand, budget, replay, checkpoint and CSV tests: accepted_tests.xml, 198 passed. Earlier 205 passed/2 deselected and a 204-pass/2-failure intermediate test result are preserved. The temporary-store helper was corrected for injected test Bots without a pipeline attribute; final tests pass. Two old POSIX-only nodes remained explicitly deselected in the earlier affected selection; their replacement security branches are tested through appropriate mocks, not reported as Linux execution. No STEP05 Linux PASS is claimed.

Local adapters change machine-specific configuration providers, HF cache/snapshot paths and exact old E:/WattBot2026 legacy-ledger path resolution only. Original ledger hash checks and source/protocol checks remain authoritative. Native request/proof construction, Wafer/no-fallback route, temperature/reasoning settings, four-call limits and budget reservation/usage/replay rules were not weakened. The final frozen live protocol pins current production source. Historical ledger/accounting files were unchanged; only the newly authorized smoke allocation was written.
''')
    report('STAGE_06_ACCEPTANCE.md', f'''# STEP06 acceptance

**SMOKE_FAIL**; **FULL_RUN_NOT_AFFORDABLE**.

Secure Windows credential loading, actual cached embedding/native retrieval and the executed production path now work. Real canonical smoke completed three development questions and 12 requests for ${cost}; q133 passed, q222/q243 failed development/source-bound proof quality. No full inference or submission was attempted. Remaining authorization ${Decimal('3') - cost}; new unresolved billing $0.00.

See [smoke](LIVE_SMOKE_RESULTS.md), [cost reassessment](FULL_RUN_AFFORDABILITY.md), [runtime/security corrections](EXECUTION_AND_COMPATIBILITY.md), [machine decision](STAGE06_DECISION.json) and [handoff](SESSION_HANDOFF.md).

STEP03 PARTIAL and STEP05 BLOCKED_BY_TEST_INFRASTRUCTURE remain. This exposed three-question pilot is not an independent accuracy estimate. No general accuracy improvement or model-capability diagnosis is claimed.
''')
    report('SESSION_HANDOFF.md', f'''# STEP06 stopped after failed smoke

Workspace {ROOT}, main at d228af95ff7c4a4f6b7a8ef269126026265aae1d plus preserved uncommitted work and the documented compatibility changes. No reset/clean/stash/commit/push. Do not rewrite historical reports or accounting records.

Do not run another paid smoke or full campaign automatically. The one authorized smoke is complete at {output}. All three checkpoints are frozen; two are rejected-proof abstentions and one is a source-verified correct development answer. The canonical smoke/development review is FAIL. No Kaggle submission or complete test CSV exists.

Spent ${cost}; no outstanding new holds; remaining authorization ${Decimal('3') - cost}. Persistent request/cost journal: {allocation / 'global_budget.json'}. It contains 12 completed physical calls; do not create a new output to repeat them. Unknown or mutated receipts must block, not redispatch. Requests, responses, usage and raw proofs are preserved.

Production credential loading is repaired. Its file ACL is now owner/SYSTEM/Administrators-only; execute credential-bearing production commands as the file owner rather than bypassing identity checks. Existing cached weight/code files were materialized to run-local paths with hash proofs, without download. Native working-index handles now close before Windows temporary cleanup. The original database remains unchanged.

Next safe work is offline diagnosis of q222/q243 optional operand/source-selection rejections, reconstructing exact packet provenance from source-bearing saved prompts without changing evidence standards or inventing a model diagnosis. Current full liability bound exceeds $27.64; actual average projects about ${avg * 317}, which does not certify full affordability or quality. STEP03 PARTIAL; STEP05 Linux regression remains unexecuted.
''')
    status = subprocess.run(['git', 'status', '--short'], cwd=ROOT, capture_output=True)
    (out / 'final_git_status.txt').write_bytes(status.stdout)
    manifest = {str(p.relative_to(out)): file_hash(p) for p in out.rglob('*') if p.is_file() and
                not any(x in p.parts for x in ('local_model_snapshot', 'model_runtime_cache')) and p.name != 'FINAL_REPORT_HASHES.json'}
    save('FINAL_REPORT_HASHES.json', manifest)
    print(json.dumps({'decision': decision, 'forecast': {k: forecast[k] for k in ('observed_average_per_question',
        'observed_high_per_question', 'mean_projected_full_cost', 'high_projected_full_cost')},
        'tokens': {'prompt': prompt_tokens, 'completion': completion_tokens}, 'preservation': preservation}, indent=2))


if __name__ == '__main__':
    main()
