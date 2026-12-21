"""Staged, instrumented call through the canonical WattBot semantic run path.

`prepare` and `preflight` do not dispatch completions. `dispatch-q222` uses the
canonical RunBudget and SubmissionKohakuWattBot path, but stops before q243 and
stops before proof generation if the live evidence/coverage is incomplete.
"""
from __future__ import annotations

import argparse
import asyncio
from dataclasses import asdict
from datetime import datetime, timezone
from decimal import Decimal
import hashlib
import json
import os
from pathlib import Path, PureWindowsPath
import socket
import sys
import time
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT), str(Path(__file__).parent)]
from canonical_offline import configuration, zero_dispatch
from wattbot.generation import api_budget; from wattbot.native import kohaku_live, submission_run as canonical
from wattbot.common import file_hash
from wattbot.contracts import ContractError
from wattbot.evidence.chains import EvidenceAssessment, ProcessingOutcome
from wattbot.generation.openrouter_resume import load_openrouter
from wattbot.storage import save

OUT = ROOT / 'outputs/research/semantic_evidence_program/live_semantic_diagnostic_20261118/attempt04'
RUN = ROOT / 'outputs/runs/live_semantic_diagnostic_20261118_attempt04'
RUNTIME = ROOT / 'outputs/research/semantic_evidence_program/step6/run_20261118T062602Z/runtime3'
CONFIG = ROOT / 'archive/repro/local/semantic_runtime.json'
PROFILE = 'semantic_candidate'
STOP_MARKER = 'LIVE_DIAGNOSTIC_STAGE_STOP'


class DiagnosticStop(RuntimeError):
    pass


def save_json(path: Path, value):
    save(path, value)


def canonical_json(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'))


def sha(value):
    return hashlib.sha256(canonical_json(value).encode('utf-8')).hexdigest()


def cache_environment(_root):
    cache = RUNTIME / 'model_runtime_cache'
    env = {'HF_HOME': str(cache), 'HF_HUB_CACHE': str(cache / 'hub'),
        'HF_MODULES_CACHE': str(cache / 'modules'), 'HF_HUB_OFFLINE': '1',
        'TRANSFORMERS_OFFLINE': '1', 'HF_HUB_DISABLE_TELEMETRY': '1',
        'CUDA_VISIBLE_DEVICES': '', 'OMP_NUM_THREADS': '4', 'MKL_NUM_THREADS': '4',
        'TOKENIZERS_PARALLELISM': 'false'}
    os.environ.update(env)
    return env


def model_path(root, value, original):
    asset = json.loads((ROOT / 'outputs/research/backbone_duel_20261114/jina_snapshot.json').read_text())
    return RUNTIME / 'local_model_snapshot' if str(value) == asset['snapshot'] else original(root, value)


def ledger_path(root, value, original):
    windows, prefix = PureWindowsPath(str(value)), PureWindowsPath('E:/WattBot2026')
    if tuple(p.casefold() for p in windows.parts[:len(prefix.parts)]) == tuple(p.casefold() for p in prefix.parts):
        tail = windows.parts[len(prefix.parts):]
        if '..' in tail:
            raise ContractError('Legacy accounting path escape rejected')
        target = root.joinpath(*tail).resolve()
        if not target.is_relative_to(Path(root).resolve()):
            raise ContractError('Legacy accounting path escape rejected')
        return target
    return original(root, value)


def prepare():
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / 'local_config').mkdir(exist_ok=True)
    local_profile, equivalence = configuration(CONFIG, OUT / 'local_config')
    original_resolver = kohaku_live.workspace_path
    with patch.object(canonical, 'canonical_profile', local_profile), \
         patch.object(kohaku_live, 'workspace_path', lambda root, value: model_path(root, value, original_resolver)), \
         patch.object(canonical, 'configure_native_environment', cache_environment):
        protocol = canonical.canonical_prepare(ROOT, RUN, PROFILE, 'smoke')
        with zero_dispatch():
            dry = asyncio.run(canonical.canonical_dry_run(ROOT, RUN, native_retrieval=True))
    if dry.get('passed') is not True or dry.get('actual_end_to_end_model_inference') is not False:
        raise ContractError('Semantic candidate canonical offline safety gate failed')
    if dry.get('native_retrieval', {}).get('executed') is not True:
        raise ContractError('Native retrieval preflight did not execute')
    forecast = protocol['forecast']
    if Decimal(forecast['strict_cost_upper_bound']) > Decimal('0.70'):
        raise ContractError('Conservative semantic diagnostic bound exceeds $0.70')
    if Decimal(forecast['required_total_allocation']) + Decimal('0.013830440') > Decimal('3.00'):
        raise ContractError('Diagnostic allocation exceeds the remaining STEP 06 authorization')
    save_json(OUT / 'PREPARED_PROTOCOL_SUMMARY.json', {
        'protocol_sha256': file_hash(RUN / 'protocol.json'), 'profile_sha256': protocol['profile_sha256'],
        'profile': protocol['profile'], 'cohort': protocol['cohort'], 'question_ids': protocol['question_ids'],
        'source_hashes_sha256': sha(protocol['source_hashes']), 'index_sha256': file_hash(Path(protocol['index']) / 'native.db'),
        'pdf_manifest_sha256': sha(protocol['pdf_hashes']), 'input_sha256': file_hash(RUN / 'inputs.json'),
        'model': protocol['limits']['model'], 'provider': 'Wafer-pinned per production routing',
        'semantic_runtime': protocol['semantic_runtime'], 'forecast': forecast,
        'offline_validation': {'passed': dry['passed'], 'new_api_calls': dry['new_api_calls'],
            'native_retrieval_executed': dry['native_retrieval']['executed'],
            'native_packets': dry['native_retrieval']['packets'],
            'index_rebuilt': dry['native_retrieval']['trace']['index_rebuilt'],
            'model_inference': dry['actual_end_to_end_model_inference']},
        'config_path_equivalence_sha256': file_hash(OUT / 'local_config/PATH_ONLY_EQUIVALENCE.json'),
        'configuration_fingerprint': sha({'protocol_sha256': file_hash(RUN / 'protocol.json'),
            'profile_sha256': protocol['profile_sha256'], 'policy_sha256': protocol['policy_sha256'],
            'index_sha256': file_hash(Path(protocol['index']) / 'native.db'),
            'input_sha256': file_hash(RUN / 'inputs.json'), 'source_hashes': protocol['source_hashes'],
            'provider': 'Wafer', 'model': protocol['limits']['model'], 'forecast': forecast})})
    return protocol


def windows_single_writer_receipt():
    import psutil
    parents = {os.getpid()}
    try:
        parents.update(process.pid for process in psutil.Process().parents())
    except psutil.Error:
        pass
    markers = ('wattbot.native.submission_run', 'wattbot inference run', 'wattbot inference smoke',
        'live_smoke.py', 'runtime_readiness.py', 'openrouter_resume.py', 'live_semantic_diagnostic.py')
    competing = []
    for proc in psutil.process_iter(['pid', 'name', 'cmdline']):
        if proc.info['pid'] in parents or (proc.info['name'] or '').casefold() not in {'python.exe', 'pythonw.exe'}:
            continue
        command = ' '.join(proc.info.get('cmdline') or ()).casefold()
        if any(marker in command for marker in markers):
            competing.append({'pid': proc.info['pid'], 'name': proc.info['name']})
    if competing:
        raise ContractError('Competing WattBot provider worker found; no dispatch')
    receipt = {'schema': 1, 'workspace': str(ROOT), 'hostname': socket.gethostname(),
        'windows_workers_stopped': True, 'windows_workers_will_not_resume_concurrently': True,
        'confirmation_source': 'explicit_user_confirmation',
        'confirmation': 'Current user authorizes this single staged semantic diagnostic in this Windows workspace, capped at $0.70 new spend and $3.00 total STEP 06 spend; stop on the first failing stage and use the canonical persistent budget journal.',
        'processes_verified': True, 'process_inventory': 'psutil Windows process list; matching WattBot production/provider command lines only',
        'competing_workers': competing, 'checked_at': datetime.now(timezone.utc).isoformat()}
    save_json(RUN / 'single_writer.json', receipt)
    return receipt


async def preflight():
    OUT.mkdir(parents=True, exist_ok=True)
    protocol = canonical.canonical_load(ROOT, RUN)
    if protocol['profile'] != PROFILE or protocol['question_ids'] != ['q222', 'q243', 'q133']:
        raise ContractError('Prepared semantic cohort/protocol changed')
    single = windows_single_writer_receipt()
    template = canonical.read(RUN / 'authorization.template.json')
    authorization = dict(template, authorized=True, confirmation_source='explicit_user_confirmation',
        confirmation='User instruction 2026-11-18: execute a bounded real model-backed STEP01/02 semantic diagnostic through the existing DeepSeek/Wafer route; new diagnostic spend ceiling $0.70, total STEP06 ceiling $3.00, stop before proof if required evidence is incomplete; no full inference or Kaggle submission.',
        ownership_receipt=str(RUN / 'single_writer.json'),
        ownership_receipt_sha256=file_hash(RUN / 'single_writer.json'),
        note='One staged semantic diagnostic only. Canonical forecast caps this run below the user ceiling; not a full inference authorization.')
    canonical.save_once(RUN / 'authorization.json', authorization)
    original_resolver = api_budget.workspace_path
    with patch.object(canonical, 'configure_native_environment', cache_environment), \
         patch.object(api_budget, 'workspace_path', lambda root, value: ledger_path(root, value, original_resolver)):
        receipt = await canonical.canonical_preflight(ROOT, RUN, RUN / 'authorization.json')
    if receipt.get('physical_requests') != 0:
        raise ContractError('New diagnostic allocation is not empty before dispatch')
    save_json(OUT / 'PREFLIGHT_RECEIPT.json', {
        'canonical_preflight': canonical.read(RUN / 'live_preflight.json'),
        'allocation': receipt, 'single_writer_sha256': file_hash(RUN / 'single_writer.json'),
        'authorization_sha256': file_hash(RUN / 'authorization.json'),
        'protocol_sha256': file_hash(RUN / 'protocol.json'),
        'physical_calls_before_dispatch': 0, 'paid_spend_before_dispatch_usd': '0.00'})
    return receipt


def requirement_is_actionable(contract):
    return (contract is not None and contract.runtime_status == 'model_response' and
        contract.interpretation_status in {'resolved', 'partially_resolved'} and
        bool(contract.facts or contract.relations or contract.numerical_requirements or
             contract.operations or contract.comparisons or contract.scopes or
             contract.table_requirements or contract.source_roles))


def typed(value):
    if value is None:
        return None
    return value.as_dict() if hasattr(value, 'as_dict') else asdict(value) if hasattr(value, '__dataclass_fields__') else value


def source_packet_rows(prompt):
    data = json.loads(prompt)
    rows = data.get('original_sources', [])
    return [{'id': row.get('id'), 'doc_id': row.get('doc_id'), 'page': row.get('page'),
        'source_kind': row.get('source_kind'), 'line_count': len(row.get('lines', [])),
        'has_table': isinstance(row.get('table'), dict)} for row in rows]


def requirement_coverage_check(bot, prompt):
    requirements = bot.last_question_requirements
    coverage = bot.last_semantic_evidence_coverage
    data = json.loads(prompt)
    source_ids = {row.get('id') for row in data.get('original_sources', [])}
    issues = []
    if requirements is None or coverage is None:
        return False, ['STEP01_OR_STEP02_UNAVAILABLE']
    if coverage.assessment != EvidenceAssessment.SUPPORTED or coverage.processing_outcome != ProcessingOutcome.SUCCESS:
        issues.append('OVERALL_COVERAGE_NOT_SUPPORTED')
    requirement_rows = {row.requirement_id: row for row in coverage.requirements}
    required = []
    for group in (requirements.facts, requirements.relations, requirements.numerical_requirements,
                  requirements.operations, requirements.comparisons, requirements.scopes,
                  requirements.table_requirements, requirements.source_roles):
        required.extend(row.id for row in group if getattr(row, 'required', True))
    for identifier in required:
        row = requirement_rows.get(identifier)
        if row is None or row.assessment != EvidenceAssessment.SUPPORTED or not row.support_anchors:
            issues.append('REQUIRED_REQUIREMENT_UNSUPPORTED:' + identifier)
            continue
        if any(anchor.evidence_id not in source_ids for anchor in row.support_anchors):
            issues.append('SUPPORTED_ANCHOR_DROPPED_FROM_PROMPT:' + identifier)
    for item in requirements.table_requirements:
        if item.required:
            row = requirement_rows.get(item.id)
            if row is None or row.assessment != EvidenceAssessment.SUPPORTED or not any(
                    anchor.table_context is not None for anchor in row.support_anchors):
                issues.append('REQUIRED_TABLE_CELL_CONTEXT_UNAVAILABLE:' + item.id)
            elif not any(source.get('id') in {a.evidence_id for a in row.support_anchors}
                         and source.get('has_table') for source in data.get('original_sources', [])):
                issues.append('TABLE_ANCHOR_NOT_SERIALIZED:' + item.id)
    return not issues, issues


def calls_for_question(budget, protocol, question_id):
    entries = [entry for entry in budget._read()['entries'] if entry['question_id'] == question_id]
    rows = []
    for entry in entries:
        response_path = budget.directory / f"response-{entry['number']:04d}.json"
        response = canonical.read(response_path) if response_path.exists() else {}
        response_sha = file_hash(response_path) if response_path.exists() else None
        usage = entry.get('usage', {})
        rows.append({'number': entry['number'], 'candidate': entry['candidate'],
            'status': entry['status'], 'reservation_usd': entry['reservation_dollars'],
            'actual_usd': entry.get('actual_cost'), 'input_tokens': usage.get('prompt_tokens'),
            'output_tokens': usage.get('completion_tokens'), 'latency_seconds': entry.get('seconds'),
            'response_id': response.get('id'), 'request_sha256': entry.get('request_hash'),
            'response_artifact_sha256': response_sha, 'provider': response.get('provider'),
            'model': response.get('model')})
    return rows


class DiagnosticBot(canonical.SubmissionKohakuWattBot):
    async def answer(self, question, *, question_metadata=None, question_requirements=None):
        if question.id != 'q222':
            raise DiagnosticStop('STAGED_STOP_BEFORE_Q243; q222 gate controls continuation')
        completion = getattr(self.requirement_planner, 'complete', self.requirement_planner)
        begin = getattr(completion, 'begin_question', None)
        if begin:
            begin(question.id)
        contract = await self.plan_question_requirements(question, metadata=question_metadata)
        call_rows = list(getattr(completion, 'calls', ()))
        receipt = {'execution': True, 'question_id': question.id,
            'input_sha256': hashlib.sha256((question.question + '\0' + question.answer_unit).encode()).hexdigest(),
            'typed_output': contract.as_dict() if contract else None,
            'output_sha256': sha(contract.as_dict()) if contract else None,
            'runtime_status': getattr(contract, 'runtime_status', 'missing'),
            'interpretation_status': getattr(contract, 'interpretation_status', 'missing'),
            'adapter_calls': call_rows, 'downstream_consumer': 'SubmissionKohakuWattBot.answer(question_requirements=typed_contract)'}
        save_json(OUT / 'q222_step01.json', receipt)
        if not requirement_is_actionable(contract):
            raise DiagnosticStop('STEP01_NOT_ACTIONABLE; native synthesis and STEP02 skipped')
        return await super().answer(question, question_metadata=question_metadata,
                                    question_requirements=contract)

    async def refine_native(self, question, native, *, complete=None):
        if question.id != 'q222':
            raise DiagnosticStop('STAGED_STOP_BEFORE_Q243; q222 gate controls continuation')
        coverage = self.last_semantic_evidence_coverage
        recovery = self.last_evidence_gap_recovery_report
        evidence = tuple(self.last_kohaku_evidence or ())
        step2 = {'execution': coverage is not None, 'input_sha256': sha({
                'question': question.question, 'evidence_ids': [e.packet.id for e in evidence]}),
            'input_source_ids': [e.packet.id for e in evidence],
            'native_retrieval_queries': native.get('retrieval_queries'),
            'native_source_ids': [{'id': e['node_id'], 'doc_id': e['doc_id'], 'page': e.get('page'),
                'source_sha256': e.get('metadata', {}).get('source_sha256')} for e in native.get('evidence', [])],
            'coverage': typed(coverage), 'coverage_sha256': sha(typed(coverage)),
            'assessor_calls': list(getattr(getattr(self.semantic_relation_assessor, 'complete',
                self.semantic_relation_assessor), 'calls', ())),
            'downstream_consumer': 'EvidenceGapRecoveryController.run'}
        save_json(OUT / 'q222_step02.json', step2)
        step3 = {'execution': recovery is not None, 'typed_report': typed(recovery),
            'typed_report_sha256': sha(typed(recovery)), 'same_object_retained_for_step04': recovery is self.last_evidence_gap_recovery_report,
            'recovered_evidence_ids': list(getattr(recovery, 'recovered_evidence_ids', ())),
            'rejected_evidence': typed(getattr(recovery, 'nodes_rejected', ())),
            'downstream_consumer': 'SubmissionKohakuWattBot.refine_native / prepare_view'}
        save_json(OUT / 'q222_step03.json', step3)
        save_json(OUT / 'q222_native.json', {'retrieval_queries': native.get('retrieval_queries'),
            'native_submission': native.get('submission'), 'evidence_ids': [e['node_id'] for e in native.get('evidence', [])],
            'source_ids': step2['native_source_ids'], 'native_prompt_sha256': hashlib.sha256(
                str(native.get('prompt', '')).encode()).hexdigest(),
            'native_response_sha256': hashlib.sha256(str(native.get('raw_response', '')).encode()).hexdigest(),
            'native_call_receipts': self.native_budget.calls})
        complete = GuardedProofCompletion(self.budget, self.limits, self.scientific_tag, question.id, self)
        try:
            result = await super().refine_native(question, native, complete=complete)
            return result
        except DiagnosticStop:
            raise
        finally:
            save_json(OUT / 'q222_step04.json', {'execution': complete.prompt_receipt is not None,
                'receipt': complete.prompt_receipt, 'semantic_proof_integration': self.last_semantic_proof_receipt,
                'typed_recovery_object_id': id(recovery) if recovery is not None else None,
                'typed_recovery_retained': recovery is self.last_evidence_gap_recovery_report,
                'downstream_effect': 'prompt captured; dispatch only if supported requirements and bound anchors all serialize'})


class GuardedProofCompletion(canonical.SubmissionProofCompletion):
    def __init__(self, budget, limits, tag, question_id, bot):
        super().__init__(budget, limits, tag, question_id)
        self.bot = bot
        self.prompt_receipt = None

    def __call__(self, system, prompt):
        sources = source_packet_rows(prompt)
        complete, reasons = requirement_coverage_check(self.bot, prompt)
        input_bytes = len(json.dumps({'model': self.limits.model, 'messages': [
            {'role': 'system', 'content': system}, {'role': 'user', 'content': prompt}],
            'temperature': 0, 'max_tokens': self.limits.max_output_tokens,
            'response_format': {'type': 'json_object'}, 'provider': {'max_price': {'request': '0'}}},
            ensure_ascii=False).encode('utf-8'))
        body, reservation = self.limits.request({'model': self.limits.model, 'messages': [
            {'role': 'system', 'content': system}, {'role': 'user', 'content': prompt}],
            'temperature': 0, 'max_tokens': self.limits.max_output_tokens,
            'response_format': {'type': 'json_object'}, 'provider': {'max_price': {'request': '0'}}})
        self.prompt_receipt = {'status': 'READY' if complete else 'INCOMPLETE_STOP_BEFORE_DISPATCH',
            'system_sha256': hashlib.sha256(system.encode()).hexdigest(),
            'prompt_sha256': hashlib.sha256(prompt.encode()).hexdigest(),
            'prompt_bytes': len(prompt.encode()), 'serialized_request_bytes': len(json.dumps(body, ensure_ascii=False).encode()),
            'input_byte_bound_for_tokens': input_bytes, 'conservative_reservation_usd': str(reservation),
            'source_packets': sources, 'source_packet_ids': [row['id'] for row in sources],
            'coverage_check': {'complete': complete, 'reasons': reasons},
            'proof_schema_available': all(token in system for token in ('status answer_type facts', 'recovery_queries')),
            'proof_system_sha256': hashlib.sha256(system.encode()).hexdigest(),
            'typed_requirements_sha256': sha(typed(self.bot.last_question_requirements)),
            'typed_recovery_report_sha256': sha(typed(self.bot.last_evidence_gap_recovery_report))}
        save_json(OUT / 'q222_final_proof_prompt_receipt.json', self.prompt_receipt)
        save_json(OUT / 'q222_final_proof_prompt.json', {'system': system, 'prompt': prompt})
        if not complete:
            raise DiagnosticStop('REQUIRED_EVIDENCE_INCOMPLETE; stop before scientific proof generation')
        return super().__call__(system, prompt)


async def dispatch_q222():
    protocol = canonical.canonical_load(ROOT, RUN)
    if protocol['profile'] != PROFILE:
        raise ContractError('Only the frozen semantic candidate can run this diagnostic')
    if not (RUN / 'live_preflight.json').is_file():
        raise ContractError('Canonical paid preflight is missing')
    load_openrouter(ROOT)
    original_model_resolver = kohaku_live.workspace_path
    original_ledger_resolver = api_budget.workspace_path
    hooks = [patch.object(canonical, 'configure_native_environment', cache_environment),
        patch.object(kohaku_live, 'workspace_path', lambda root, value: model_path(root, value, original_model_resolver)),
        patch.object(api_budget, 'workspace_path', lambda root, value: ledger_path(root, value, original_ledger_resolver)),
        patch.object(canonical, 'SubmissionKohakuWattBot', DiagnosticBot)]
    with hooks[0], hooks[1], hooks[2], hooks[3]:
        try:
            await canonical.canonical_run(ROOT, RUN, RUN / 'authorization.json')
        except DiagnosticStop as stop:
            save_json(OUT / 'DISPATCH_STOP_RECEIPT.json', {'stop_reason': str(stop),
                'at': datetime.now(timezone.utc).isoformat(), 'no_automatic_retry': True})
    protocol = canonical.canonical_load(ROOT, RUN)
    from wattbot.generation.run_budget import RunBudget
    budget = RunBudget(ROOT, RUN, RUN / 'authorization.json')
    calls = calls_for_question(budget, protocol, 'q222')
    save_json(OUT / 'q222_budget.json', {'calls': calls, 'budget': budget.receipt(),
        'total_q222_actual_usd': str(sum((Decimal(row['actual_usd'] or '0') for row in calls), Decimal(0))),
        'provider': sorted({row.get('provider') for row in calls if row.get('provider')}),
        'models': sorted({row.get('model') for row in calls if row.get('model')})})
    checkpoint = RUN / 'questions/q222.json'
    if checkpoint.exists():
        save_json(OUT / 'q222_live_checkpoint_summary.json', canonical.read(checkpoint))
    return calls


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=('prepare', 'preflight', 'dispatch-q222'))
    args = parser.parse_args()
    if args.action == 'prepare':
        protocol = prepare()
        print(json.dumps({'status': 'PREPARED', 'protocol_sha256': file_hash(RUN / 'protocol.json'),
            'forecast': protocol['forecast']}, indent=2))
    elif args.action == 'preflight':
        result = asyncio.run(preflight())
        print(json.dumps({'status': 'PREFLIGHT_PASS_NO_PAID_CALLS', 'allocation': result}, indent=2))
    else:
        calls = asyncio.run(dispatch_q222())
        print(json.dumps({'status': 'Q222_STAGED_DIAGNOSTIC_COMPLETE_OR_STOPPED',
            'physical_calls': len(calls), 'receipt_dir': str(OUT)}, indent=2))


if __name__ == '__main__':
    main()
