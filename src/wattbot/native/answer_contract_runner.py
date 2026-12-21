"""Run the frozen Stage 9 native-only A/B with shared retrieval and RunBudget.

No proof path is constructed here. One provider-backed Kohaku planner result and
one local retrieval packet are reused for the two native answer generations.
All paid dispatches pass through the canonical RunBudget/SharedBudget journal.
"""
from __future__ import annotations

import argparse
import asyncio
import hashlib
import importlib.util
import json
import os
import re
import socket
import sys
import time
import urllib.request
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
RUN_ID = 'stage9_native_ab_20261122T021512Z_4e7622ab'
RUN = ROOT / 'outputs/research/stage9_native_ab' / RUN_ID
MODEL = 'deepseek/deepseek-v4.1-flash-1017'
PROVIDER = 'Wafer'
INPUT_PRICE_CEILING = '0.038000000'
OUTPUT_PRICE_CEILING = '0.5000000'
MAX_REQUEST_BYTES = 256000
MAX_OUTPUT_TOKENS = 4096
QUESTION_RE = re.compile(r'q\d{3,4}$', re.I)

from wattbot.generation.api_budget import SharedBudget, money, validate_replay_response
from wattbot.common import file_hash
from wattbot.contracts import ContractError, Question
from wattbot.generation.openrouter_resume import WaferLimit, load_openrouter
from wattbot.storage import save


def sha_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def serialized_request_sizes(body):
    """Return both guard UTF-8 and exact llm_io transport JSON byte sizes."""
    source_utf8 = len(json.dumps(body, ensure_ascii=False).encode('utf-8'))
    transport_utf8 = len(json.dumps(body).encode('utf-8'))
    return source_utf8, transport_utf8


def read_json(path: Path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def manifest():
    path = RUN / 'FRESH_COHORT_MANIFEST.json'
    expected = '739fa794198316565052915d62b433f4e11ce142b95af676a8e772f34e103abd'
    if file_hash(path) != expected:
        raise ContractError('Frozen Stage 9 cohort manifest hash changed')
    data = read_json(path)
    if data.get('run_id') != RUN_ID or len(data.get('questions', [])) != 20:
        raise ContractError('Frozen Stage 9 cohort identity or size changed')
    ids = [q['id'] for q in data['questions']]
    if len(set(ids)) != 20 or ids != data.get('selected_question_ids'):
        raise ContractError('Frozen Stage 9 question order/uniqueness changed')
    return data


def make_source_snapshot():
    """Hash pinned execution inputs and all original corpus PDF identities."""
    from wattbot.corpus.store import Corpus

    corpus = Corpus.load(ROOT)
    index = ROOT / 'outputs/research/backbone_duel_20261114/kohaku_index'
    index_manifest = index / 'manifest.json'
    if not index_manifest.is_file():
        raise ContractError('Canonical Kohaku index manifest missing')
    idx = read_json(index_manifest)
    if idx.get('documents') != 122 or idx.get('embedding_dimension') != 1024:
        raise ContractError('Canonical 122-document/1024-dimension index identity changed')
    pdfs = {}
    for doc_id, metadata in sorted(corpus.documents.items()):
        path = ROOT / 'data/papers' / (doc_id + '.pdf')
        actual = file_hash(path)
        if actual != metadata.get('source_sha256'):
            raise ContractError('Pinned source PDF hash mismatch: ' + doc_id)
        pdfs[doc_id] = {'path': path.relative_to(ROOT).as_posix(), 'sha256': actual,
                        'size_bytes': path.stat().st_size}
    index_files = {}
    for path in sorted(index.rglob('*')):
        if path.is_file() and not path.name.endswith('.lock'):
            index_files[path.relative_to(ROOT).as_posix()] = file_hash(path)
    code_paths = [
        'src/wattbot/generation/api_budget.py', 'src/wattbot/generation/run_budget.py', 'src/wattbot/generation/transport.py',
        'src/wattbot/generation/openrouter_resume.py', 'src/wattbot/submission/serialization.py',
        'src/wattbot/native/kohaku_live.py', 'src/wattbot/native/kohaku_production.py',
        'src/wattbot/native/submission_run.py', 'src/wattbot/native/production_run.py',
        'src/wattbot/corpus/store.py', 'src/wattbot/contracts.py', 'src/wattbot/storage.py',
        'src/wattbot/native/ab_runner.py', 'src/wattbot/native/answer_contract_runner.py',
        'Score.py', 'configs/inference/candidate.json',
        'configs/inference/answer_contract_candidate.json',
        'outputs/research/stage9_answer_contract_repair/FROZEN_CHALLENGER.json',
        'outputs/research/LOCKED_DEV_EVAL_MANIFEST.json',
        'outputs/research/backbone_duel_20261114/jina_snapshot.json',
        'outputs/research/backbone_duel_20261114/kohaku_index/manifest.json',
        'data/raw/metadata.csv', 'data/processed/parse_manifest.json',
        'indexes/bm25/chunks.jsonl',
    ]
    source_hashes = {str(ROOT / rel): file_hash(ROOT / rel) for rel in code_paths}
    for rel, sha in index_files.items():
        source_hashes[str(ROOT / rel)] = sha
    for doc_id, item in pdfs.items():
        source_hashes[str(ROOT / item['path'])] = item['sha256']
    return corpus, {'upstream_index_manifest_sha256': file_hash(index_manifest),
                    'upstream_commit': idx.get('upstream_commit'),
                    'embedding_dimension': idx.get('embedding_dimension'),
                    'corpus_fingerprint': corpus.fingerprint,
                    'pdfs': pdfs, 'index_files': index_files,
                    'index_files_sha256': sha_bytes(json.dumps(index_files, sort_keys=True).encode()),
                    'source_hashes': source_hashes}


def run_protocol():
    cohort = manifest()
    frozen_path = ROOT / 'outputs/research/stage9_answer_contract_repair/FROZEN_CHALLENGER.json'
    frozen = read_json(frozen_path)
    if file_hash(frozen_path) != '28988d295d48b1adb2358ed819706ddde9bd84734359666c0f6d07c4304b07a5':
        raise ContractError('Frozen Stage 9 challenger manifest hash changed')
    expected = frozen['source_sha256']
    for rel, digest in expected.items():
        if file_hash(ROOT / rel) != digest:
            raise ContractError('Frozen Stage 9 implementation fingerprint changed: ' + rel)
    score_hash = file_hash(ROOT / 'Score.py')
    if score_hash != frozen['scorer_sha256']:
        raise ContractError('Official scorer fingerprint changed')
    corpus, source = make_source_snapshot()
    limits = {
        'model': MODEL, 'input_per_million': INPUT_PRICE_CEILING,
        'output_per_million': OUTPUT_PRICE_CEILING, 'context_tokens': 1048576,
        'max_output_tokens': MAX_OUTPUT_TOKENS, 'max_request_bytes': MAX_REQUEST_BYTES,
        'deadline_seconds': 120,
    }
    tags = ['stage9_shared_planner', 'stage9_A_native', 'stage9_B_candidate']
    worst_per_request = ((Decimal(MAX_REQUEST_BYTES + 8192) * money(INPUT_PRICE_CEILING)) +
                         (Decimal(MAX_OUTPUT_TOKENS) * money(OUTPUT_PRICE_CEILING))) / Decimal(1000000)
    worst_case_requests = len(cohort['questions']) * len(tags)
    worst_case = worst_per_request * worst_case_requests
    hard_cap, reserve = money('0.60'), money('0.05')
    working_cap = hard_cap - reserve
    protocol = {
        'schema': 1, 'run_id': RUN_ID, 'task': 'Stage 9 native answer-contract A/B',
        'experiment_kind': 'native_answer_contract_ab', 'profile': 'answer_contract_candidate',
        'cohort': 'development-manifest:' + RUN_ID,
        'cohort_manifest': str((RUN / 'FRESH_COHORT_MANIFEST.json').resolve()),
        'cohort_manifest_sha256': file_hash(RUN / 'FRESH_COHORT_MANIFEST.json'),
        'question_ids': cohort['selected_question_ids'], 'cohort_question_texts_sha256': cohort['cohort_question_texts_sha256'],
        'candidate_profiles': {
            'A': {'path': 'configs/inference/candidate.json', 'sha256': file_hash(ROOT / 'configs/inference/candidate.json'),
                  'tag': tags[1]},
            'B': {'path': 'configs/inference/answer_contract_candidate.json', 'sha256': frozen['challenger_config_sha256'],
                  'tag': tags[2]},
        },
        'treatment_differences': ['B-only answer_unit clarification system-prompt suffix',
            'B-only explicit Boolean marker normalization for embedded True or False: markers'],
        'shared_retrieval': True, 'native_only': True, 'scientific_proof_enabled': False,
        'model_route': {'model': MODEL, 'provider': PROVIDER, 'endpoint': 'https://openrouter.ai/api/v1',
                        'allow_fallbacks': False, 'provider_only': ['wafer'],
                        'max_price': {'prompt': INPUT_PRICE_CEILING, 'completion': OUTPUT_PRICE_CEILING,
                                      'request': '0'}},
        'limits': limits, 'native_max_output_tokens': MAX_OUTPUT_TOKENS,
        'native_tag': tags[1], 'challenger_tag': tags[2], 'planner_tag': tags[0],
        'permitted_candidates': tags,
        'candidate_call_limits': {tag: 1 for tag in tags},
        'execution_order': 'question order; one shared provider planner/retrieval, then A, then B; sequential; no retries',
        'forecast': {'maximum_physical_requests': worst_case_requests,
            'per_question_requests': {'shared_planner': 1, 'A_native': 1, 'B_candidate': 1},
            'worst_case_per_request_usd': str(worst_per_request),
            'worst_case_total_usd': str(worst_case),
            'worst_case_basis': 'absolute guard ceiling applied to every physical request; exact frozen-cohort request-size forecast is required and budget-checked after all planners are frozen, before any native answer dispatch',
            'absolute_guard_ceiling_exceeds_working_cap': worst_case > working_cap,
            'required_working_cap': str(working_cap), 'required_total_allocation': str(hard_cap),
            'reserve': str(reserve), 'user_incremental_hard_cap_usd': '1.00',
            'shared_remaining_working_capacity_at_freeze_usd': '0.748430039'},
        'source_identity': {k: v for k, v in source.items() if k != 'source_hashes'},
        'source_hashes': source['source_hashes'], 'scorer_sha256': score_hash,
        'stage9_frozen_manifest_sha256': file_hash(frozen_path),
        'stage9_frozen_receipt_sha256': file_hash(ROOT / 'outputs/research/stage9_answer_contract_repair/RUN_RECEIPT.json'),
        'labels_accessed': False,
    }
    p = RUN / 'protocol.json'
    if p.exists():
        existing = read_json(p)
        if existing != protocol:
            allowed_source_repairs = {
                str(ROOT / 'src/wattbot/native/answer_contract_runner.py'),
                str(ROOT / 'src/wattbot/generation/run_budget.py'),
                str(ROOT / 'src/wattbot/generation/openrouter_resume.py'),
            }
            prior_sources = dict(existing.get('source_hashes', {}))
            next_sources = dict(protocol.get('source_hashes', {}))
            changed_paths = {key for key in set(prior_sources) | set(next_sources)
                if prior_sources.get(key) != next_sources.get(key)}
            for key in changed_paths:
                prior_sources.pop(key, None)
                next_sources.pop(key, None)
            prior_semantic = dict(existing, source_hashes=prior_sources)
            next_semantic = dict(protocol, source_hashes=next_sources)
            old_byte_guard = existing.get('limits', {}).get('max_request_bytes')
            new_byte_guard = protocol.get('limits', {}).get('max_request_bytes')
            expected_old_per_request = ((Decimal(old_byte_guard + 8192) * money(INPUT_PRICE_CEILING)) +
                (Decimal(MAX_OUTPUT_TOKENS) * money(OUTPUT_PRICE_CEILING))) / Decimal(1000000)
            expected_new_per_request = ((Decimal(new_byte_guard + 8192) * money(INPUT_PRICE_CEILING)) +
                (Decimal(MAX_OUTPUT_TOKENS) * money(OUTPUT_PRICE_CEILING))) / Decimal(1000000)
            for view in (prior_semantic, next_semantic):
                view['limits'] = dict(view['limits'], max_request_bytes=old_byte_guard)
                forecast = dict(view['forecast'])
                forecast.pop('worst_case_per_request_usd', None)
                forecast.pop('worst_case_total_usd', None)
                forecast.pop('worst_case_basis', None)
                forecast.pop('absolute_guard_ceiling_exceeds_working_cap', None)
                view['forecast'] = forecast
            valid_request_bound_amendment = (
                (old_byte_guard, new_byte_guard) in {(128000, 160000), (160000, 256000)} and
                existing.get('forecast', {}).get('worst_case_per_request_usd') == str(expected_old_per_request) and
                protocol.get('forecast', {}).get('worst_case_per_request_usd') == str(expected_new_per_request) and
                protocol.get('forecast', {}).get('worst_case_total_usd') == str(expected_new_per_request * worst_case_requests))
            if (prior_semantic != next_semantic or not valid_request_bound_amendment or not changed_paths or
                    not changed_paths.issubset(allowed_source_repairs)):
                raise ContractError('Existing protocol changed beyond the documented local execution repairs')
            revisions = sorted(RUN.glob('PROTOCOL_REVISION_*.json'))
            number = len(revisions) + 1
            revision = {'schema': 1, 'revision': number,
                'reason': f'Append-only infrastructure correction after exact full-cohort request reconstruction: increase only the internal serialized-request ceiling from {old_byte_guard} to {new_byte_guard} bytes. q203 wire JSON is 130108 bytes and q054 A/B wire JSON is 200772/201126 bytes; both are below the revised bound. The exact request schedule must pass a separate aggregate worst-case reservation check before any answer dispatch. No model-visible text, retrieval, cohort, generation, citation, scoring, request-count, working-cap, hard-cap, or reserve semantics change.',
                'previous_protocol_sha256': file_hash(p),
                'new_protocol_sha256': sha_bytes(json.dumps(protocol, ensure_ascii=False, indent=2).encode('utf-8') + b'\n'),
                'request_bound_amendment': {'old_bytes': old_byte_guard, 'new_bytes': new_byte_guard,
                    'q203_A_transport_json_bytes': 130108, 'q203_A_body_guard_utf8_bytes': 128681,
                    'q054_A_transport_json_bytes': 200772, 'q054_B_transport_json_bytes': 201126,
                    'request_body_tokenizer_measurement': 'unavailable; exact request sizes are bytes and reservations use byte-plus-8192 accounting',
                    'model_context_tokens': 1048576, 'max_output_tokens': MAX_OUTPUT_TOKENS,
                    'provider_body_byte_limit_documented': False,
                    'model_visible_prompts_change': False, 'retrieval_changes': False},
                'changed_source_paths': sorted(changed_paths),
                'previous_source_hashes': {key: existing['source_hashes'].get(key) for key in changed_paths},
                'new_source_hashes': {key: protocol['source_hashes'].get(key) for key in changed_paths},
                'previous_protocol': existing, 'new_protocol': protocol,
                'paid_calls_before_revision': 0, 'labels_accessed': False}
            save(RUN / f'PROTOCOL_REVISION_{number:03d}.json', revision)
            save(p, protocol)
    else:
        save(p, protocol)
    return protocol


def make_writer_receipt():
    """Bind the earlier explicit sole-writer confirmation to this host/run."""
    path = RUN / 'SINGLE_WRITER_RECEIPT.json'
    receipt = {'schema': 1, 'workspace': str(ROOT), 'hostname': socket.gethostname(),
        'windows_workers_stopped': True, 'windows_workers_will_not_resume_concurrently': True,
        'confirmation_source': 'explicit_user_confirmation',
        'confirmation': 'User confirmed: this Windows run is the sole WattBot writer.',
        'scope': RUN_ID, 'checked_at': datetime.now(timezone.utc).isoformat(),
        'process_check': 'PowerShell Get-Process python,pythonw returned no running Python processes; WMI command-line inspection was denied.'}
    if path.exists():
        existing = read_json(path)
        stable = {k: v for k, v in receipt.items() if k != 'checked_at'}
        prior_stable = {k: v for k, v in existing.items() if k != 'checked_at'}
        if prior_stable != stable:
            raise ContractError('Run-local single-writer receipt identity/authorization differs')
        return path
    save(path, receipt)
    return path


def authenticated_get(url: str, key: str | None = None):
    headers = {'Authorization': 'Bearer ' + key} if key else {}
    req = urllib.request.Request(url, headers=headers, method='GET')
    with urllib.request.urlopen(req, timeout=30) as response:
        return json.load(response)


def append_live_route_receipt(route):
    """Preserve each fresh route check while comparing only route identity."""
    base = RUN / 'LIVE_ROUTE_RECEIPT.json'
    revisions = sorted(RUN.glob('LIVE_ROUTE_RECEIPT_REVISION_*.json'))
    active = revisions[-1] if revisions else base
    if not active.exists():
        save(base, {'schema': 1, 'route': route, 'metadata_gets': 3,
            'inference_requests': 0, 'secrets_persisted': False})
        return base
    prior = read_json(active)
    prior_identity = dict(prior.get('route', {}))
    next_identity = dict(route)
    prior_identity.pop('checked_at', None)
    next_identity.pop('checked_at', None)
    if prior_identity != next_identity:
        raise ContractError('Previously verified provider route identity changed; stop before inference')
    revision_number = len(revisions) + 1
    receipt = {'schema': 1, 'route': route, 'metadata_gets': 3,
        'inference_requests': 0, 'secrets_persisted': False,
        'revision': revision_number, 'previous_receipt_sha256': file_hash(active)}
    path = RUN / f'LIVE_ROUTE_RECEIPT_REVISION_{revision_number:03d}.json'
    save(path, receipt)
    return path


def append_live_preflight_receipt(live):
    """Keep every free preflight snapshot immutable and revision-linked."""
    base = RUN / 'live_preflight.json'
    revisions = sorted(RUN.glob('LIVE_PREFLIGHT_REVISION_*.json'))
    active = revisions[-1] if revisions else base
    if not active.exists():
        save(base, live)
        return base
    prior = read_json(active)
    # The same frozen run, cohort, route, and allocation are required. A new
    # protocol/auth hash may only bind an append-only source repair revision.
    if (prior.get('remaining_allocation_required') != live.get('remaining_allocation_required') or
            prior.get('metadata_gets') != 3 or prior.get('inference_requests') != 0 or
            live.get('metadata_gets') != 3 or live.get('inference_requests') != 0):
        raise ContractError('Prior live preflight differs in run allocation or request status')
    revision_number = len(revisions) + 1
    receipt = dict(live)
    receipt['revision'] = revision_number
    receipt['previous_receipt_sha256'] = file_hash(active)
    path = RUN / f'LIVE_PREFLIGHT_REVISION_{revision_number:03d}.json'
    save(path, receipt)
    return path


def live_preflight(protocol, authorization_path):
    """Fresh free account/route GETs; no chat/completion inference requests."""
    load_openrouter(ROOT)
    key = os.environ['OPENROUTER_API_KEY']
    account = authenticated_get('https://openrouter.ai/api/v1/key', key)['data']
    credit = authenticated_get('https://openrouter.ai/api/v1/credits', key)['data']
    endpoints = authenticated_get('https://openrouter.ai/api/v1/models/' + MODEL + '/endpoints')['data']['endpoints']
    eligible = []
    for endpoint in endpoints:
        pricing = endpoint.get('pricing') or {}
        try:
            p = money(pricing['prompt']) * 1000000
            c = money(pricing['completion']) * 1000000
            request_price = money(pricing.get('request', '0'))
        except (KeyError, ValueError):
            continue
        if (endpoint.get('provider_name') == 'Wafer' and endpoint.get('status') == 0 and
                p <= money(INPUT_PRICE_CEILING) and c <= money(OUTPUT_PRICE_CEILING) and
                int(endpoint.get('context_length') or 0) >= 1048576 and
                int(endpoint.get('max_completion_tokens') or 0) >= MAX_OUTPUT_TOKENS and
                request_price == 0):
            eligible.append(endpoint)
    if not eligible:
        raise ContractError('No current Wafer endpoint meets frozen model, price, context, and request-fee limits')
    # The model-specific provider selector plus max_price bounds pin the usable
    # Wafer route. A more expensive Wafer endpoint is ineligible and cannot be used.
    chosen = sorted(eligible, key=lambda e: (money(e['pricing']['prompt']), money(e['pricing']['completion']),
                                              str(e.get('tag', ''))))[0]
    account_credit = money(credit['total_credits']) - money(credit['total_usage'])
    if account.get('limit_remaining') is not None:
        account_credit = min(account_credit, money(account['limit_remaining']))
    shared = SharedBudget.for_workspace(ROOT).receipt()
    shared_remaining = money(shared['remaining_working_dollars'])
    available = min(account_credit, shared_remaining)
    if available < money(protocol['forecast']['required_total_allocation']):
        raise ContractError('Actual credit/shared headroom is below the frozen run hard allocation')
    ledger = ROOT / 'outputs/research/backbone_api_budget/global_budget.json'
    historical = {str(ledger): file_hash(ledger)}
    for old in shared['legacy']:
        path = Path(old['path'])
        historical[str(path)] = file_hash(path)
    route = {'model': MODEL, 'provider': 'Wafer', 'endpoint': 'https://openrouter.ai/api/v1',
        'provider_only': ['wafer'], 'allow_fallbacks': False,
        'eligible_wafer_endpoint_count': len(eligible),
        'selected_endpoint': {k: chosen.get(k) for k in ('provider_name','name','tag','status','pricing',
            'context_length','max_completion_tokens')},
        'frozen_price_ceilings': {'prompt': INPUT_PRICE_CEILING, 'completion': OUTPUT_PRICE_CEILING,
            'request': '0'}, 'checked_at': datetime.now(timezone.utc).isoformat()}
    route_path = append_live_route_receipt(route)
    live = {'passed': True, 'checked_at': datetime.now(timezone.utc).isoformat(),
        'protocol_sha256': file_hash(RUN / 'protocol.json'),
        'authorization_sha256': file_hash(authorization_path),
        'available_after_holds': str(available),
        'remaining_allocation_required': protocol['forecast']['required_total_allocation'],
        'account_available_credit_usd': str(account_credit),
        'shared_remaining_working_capacity_usd': shared['remaining_working_dollars'],
        'shared_budget_receipt': shared,
        'historical_ledger_hashes': historical,
        'route_receipt': str(route_path), 'route_receipt_sha256': file_hash(route_path),
        'metadata_gets': 3, 'inference_requests': 0}
    append_live_preflight_receipt(live)
    return live


def bind_run_authorization(base_path, authorization):
    """Reuse an identical authorization or append a protocol-hash-only revision."""
    candidates = [base_path] + sorted(RUN.glob('AUTHORIZATION_REVISION_*.json'))
    prior_path = candidates[-1]
    if not prior_path.exists():
        save(base_path, authorization)
        return base_path
    prior = read_json(prior_path)
    prior_core = {k: v for k, v in prior.items() if k != '_revision'}
    if prior_core == authorization:
        return prior_path
    comparable_prior = dict(prior_core)
    comparable_next = dict(authorization)
    comparable_prior.pop('protocol_sha256', None)
    comparable_next.pop('protocol_sha256', None)
    old_request_limit = comparable_prior.get('limits', {}).get('max_request_bytes')
    new_request_limit = comparable_next.get('limits', {}).get('max_request_bytes')
    if old_request_limit != new_request_limit:
        prior_limits = dict(comparable_prior.get('limits', {}))
        next_limits = dict(comparable_next.get('limits', {}))
        prior_limits.pop('max_request_bytes', None)
        next_limits.pop('max_request_bytes', None)
        comparable_prior['limits'] = prior_limits
        comparable_next['limits'] = next_limits
    request_bound_change = (old_request_limit, new_request_limit) in {
        (128000, 160000), (160000, 256000)}
    if (comparable_prior != comparable_next or
            (old_request_limit != new_request_limit and not request_bound_change)):
        raise ContractError('Run-specific authorization exists with a scope/cap mismatch')
    revision_number = len(list(RUN.glob('AUTHORIZATION_REVISION_*.json'))) + 1
    revised = dict(authorization)
    revised['_revision'] = {
        'schema': 1, 'revision': revision_number,
        'reason': ('Append-only rebind for measured internal request-bound correction; the same Stage 9 $1 user authorization, run $0.60 hard/$0.55 working allocation, $0.05 reserve, 60 request ceiling, question cohort, model/provider, and candidates remain unchanged.' if request_bound_change else 'Append-only rebind to source-only execution-code revision; run scope and every authorization limit are unchanged.'),
        'request_bound_amendment': ({'old_bytes': old_request_limit, 'new_bytes': new_request_limit,
            'user_hard_cap_usd': '1.00', 'run_hard_cap_usd': authorization['hard_cap'],
            'run_working_cap_usd': authorization['working_cap'], 'physical_request_ceiling': authorization['maximum_physical_requests']}
            if request_bound_change else None),
        'previous_authorization_sha256': file_hash(prior_path),
        'previous_protocol_sha256': prior_core.get('protocol_sha256'),
        'new_protocol_sha256': authorization['protocol_sha256'],
    }
    path = RUN / f'AUTHORIZATION_REVISION_{revision_number:03d}.json'
    save(path, revised)
    return path


def write_offline_validation(protocol):
    import hashlib
    preflight = RUN / 'LOCAL_NATIVE_PREFLIGHT.json'
    if not preflight.is_file():
        raise ContractError('Real local retrieval/prompt preflight missing')
    data = read_json(preflight)
    if data.get('provider_calls') != 0 or data.get('paid_inference') != 0 or data.get('labels_read') is not False:
        raise ContractError('Local preflight is not offline/label-blind')
    if len(data.get('questions', [])) != 20 or not all(q.get('user_messages_identical') and q.get('retrieved_evidence_identical') for q in data['questions']):
        raise ContractError('Local A/B prompt/evidence identity check failed')
    path = RUN / 'offline_validation.json'
    receipt = {'passed': True, 'protocol_sha256': file_hash(RUN / 'protocol.json'),
        'local_preflight_sha256': file_hash(preflight), 'question_count': 20,
        'real_local_retrieval': True, 'provider_calls': 0, 'mock_provider_answer_tests': 'focused tests run separately',
        'labels_read': False, 'stage9_focused_test_command': '.\\.step5-local-env\\Scripts\\python.exe -m pytest -q tests\\test_stage9_answer_contract.py tests\\test_answer_serialization.py tests\\test_canonical_inference.py',
        'native_evidence_identical': True, 'native_user_messages_identical': True,
        'only_system_contract_differs': True, 'proof_dispatch': False}
    if path.exists() and read_json(path) != receipt:
        prior = read_json(path)
        # A source-only runner repair changes the protocol fingerprint while
        # leaving the already completed local retrieval check intact. Preserve
        # that receipt and append the refreshed binding instead of overwriting.
        immutable_fields = ('local_preflight_sha256', 'question_count',
            'real_local_retrieval', 'provider_calls', 'labels_read',
            'native_evidence_identical', 'native_user_messages_identical',
            'only_system_contract_differs', 'proof_dispatch')
        if any(prior.get(key) != receipt.get(key) for key in immutable_fields):
            raise ContractError('Offline validation differs beyond protocol/source identity')
        revisions = sorted(RUN.glob('OFFLINE_VALIDATION_REVISION_*.json'))
        if revisions and read_json(revisions[-1]).get('updated_receipt') == receipt:
            return receipt
        number = len(revisions) + 1
        save(RUN / f'OFFLINE_VALIDATION_REVISION_{number:03d}.json', {
            'schema': 1, 'revision': number,
            'reason': 'Rebound prior offline validation to append-only runner source repair; local preflight and treatment semantics unchanged.',
            'previous_receipt_sha256': file_hash(path),
            'previous_protocol_sha256': prior.get('protocol_sha256'),
            'updated_receipt': receipt})
    elif not path.exists():
        save(path, receipt)
    return receipt


class RunBudgetNativeAdapter:
    """Adapt the canonical RunBudget journal to Kohaku's begin/call interface."""
    def __init__(self, run_budget, tags):
        self.budget = run_budget
        self.tags = tags
        self.question_id = None
        self.current_tag = None
        self.calls = []

    def begin(self, question_id, role):
        if question_id not in self.budget.protocol['question_ids'] or role not in self.tags:
            raise ContractError('Native request outside frozen Stage 9 authorization')
        self.question_id, self.current_tag = question_id, self.tags[role]

    def call(self, candidate, question_id, limits, kwargs, *, pricing_verified=False):
        if question_id != self.question_id or candidate != self.current_tag or not pricing_verified:
            raise ContractError('Native candidate/request identity changed')
        tag = self.current_tag
        entries = [e for e in self.budget._read()['entries']
                   if e['candidate'] == tag and e['question_id'] == question_id]
        if len(entries) > 1:
            raise ContractError('Duplicate Stage 9 physical request entry; stop')
        if kwargs.get('temperature', 0) != 0 or kwargs.get('reasoning', {'enabled': False}) != {'enabled': False}:
            raise ContractError('Native generation settings differ from the frozen Stage 9 protocol')
        pinned_kwargs = dict(kwargs, temperature=0, reasoning={'enabled': False},
            max_tokens=MAX_OUTPUT_TOKENS, provider={'max_price': {'request': '0'}})
        body, _ = limits.request(pinned_kwargs)
        if entries:
            entry = entries[0]
            if entry.get('status') != 'completed':
                raise ContractError('Uncertain Stage 9 request; no retry')
            request_path = self.budget.directory / f"request-{entry['number']:04d}.json"
            response_path = self.budget.directory / f"response-{entry['number']:04d}.json"
            if not request_path.is_file() or not response_path.is_file():
                raise ContractError('Completed Stage 9 request archive missing')
            saved_request = json.loads(request_path.read_text(encoding='utf-8-sig'))
            response = json.loads(response_path.read_text(encoding='utf-8-sig'))
            from wattbot.common import digest
            if digest(saved_request) != entry.get('request_hash') or saved_request != body:
                raise ContractError('Completed Stage 9 request does not match the frozen replay')
            validate_replay_response(entry, response)
        else:
            response = self.budget.call(tag, question_id, limits,
                pinned_kwargs, pricing_verified=True)
            entry = self.budget._read()['entries'][-1]
        self.calls.append({'number': entry['number'], 'tag': tag,
            'question_id': question_id, 'request_hash': entry['request_hash'],
            'response_id': response.get('id'), 'actual_cost': entry.get('actual_cost'),
            'usage': entry.get('usage'), 'latency_seconds': entry.get('seconds'),
            'replayed': bool(entries)})
        return response


def serialize_prediction(question, result, arm):
    from wattbot.submission.serialization import serialize_explicit_boolean_answer, serialize_runtime_answer
    common = serialize_runtime_answer(question, result)
    return (serialize_explicit_boolean_answer(question, common, allow_embedded_boolean_type=True)
            if arm == 'B' else common)


def validate_exact_schedule_budget(*, charged, pending, working_cap, hard_cap,
                                  shared_headroom, account_headroom):
    """Fail closed unless the exact remaining frozen request schedule fits all caps."""
    charged, pending = money(charged), money(pending)
    working_cap, hard_cap = money(working_cap), money(hard_cap)
    shared_headroom, account_headroom = money(shared_headroom), money(account_headroom)
    working_remaining = working_cap - charged
    hard_remaining = hard_cap - charged
    if (pending > working_remaining or pending > hard_remaining or
            pending > shared_headroom or pending > account_headroom):
        raise ContractError('Exact remaining A/B request schedule exceeds run/shared/account available budget')
    return {'charged_or_reserved_before_answers_usd': str(charged),
        'pending_answer_worst_case_reservations_usd': str(pending),
        'projected_total_run_exposure_usd': str(charged + pending),
        'working_cap_usd': str(working_cap), 'hard_cap_usd': str(hard_cap),
        'working_remaining_usd': str(working_remaining), 'hard_remaining_usd': str(hard_remaining),
        'current_shared_headroom_usd': str(shared_headroom),
        'conservative_account_headroom_usd': str(account_headroom), 'passed': True}


def evidence_record(retrieval, corpus):
    snippets = []
    for snippet in retrieval.snippets:
        metadata = snippet.metadata or {}
        doc_id = str(metadata.get('document_id') or metadata.get('doc_id') or '')
        if doc_id not in corpus.documents:
            raise ContractError('Retrieved native snippet has unresolved source document identity')
        doc_hash = corpus.documents[doc_id].get('source_sha256')
        if not doc_hash:
            raise ContractError('Pinned corpus manifest lacks a source document hash')
        existing = metadata.get('source_sha256')
        if existing and existing != doc_hash:
            raise ContractError('Retrieved native snippet source hash conflicts with pinned corpus manifest')
        snippets.append({'node_id': str(snippet.node_id), 'document_id': doc_id,
            'document_sha256': doc_hash, 'page': metadata.get('page'),
            'text_sha256': sha_bytes(snippet.text.encode('utf-8'))})
    packed = json.dumps(snippets, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode()
    return snippets, sha_bytes(packed)


async def run_paid():
    protocol = run_protocol()
    writer = make_writer_receipt()
    write_offline_validation(protocol)
    auth_base_path = RUN / 'authorization.json'
    tags = protocol['permitted_candidates']
    auth = {'schema': 1, 'authorized': True, 'confirmation_source': 'explicit_user_confirmation',
        'confirmation': 'User authorization: Stage 9 native A/B; maximum $1.00 incremental new exposure. This run is further bounded to $0.60 total with $0.55 working and $0.05 reserve because shared remaining capacity is lower than the user cap.',
        'workspace': str(ROOT), 'output': str(RUN.resolve()),
        'protocol_sha256': file_hash(RUN / 'protocol.json'),
        'question_ids': protocol['question_ids'], 'limits': protocol['limits'],
        'provider': 'Wafer', 'permitted_candidates': tags,
        'candidate_call_limits': protocol['candidate_call_limits'],
        'maximum_physical_requests': protocol['forecast']['maximum_physical_requests'],
        'working_cap': protocol['forecast']['required_working_cap'],
        'hard_cap': protocol['forecast']['required_total_allocation'],
        'reserve': protocol['forecast']['reserve'],
        'ownership_receipt': str(writer.resolve()), 'ownership_receipt_sha256': file_hash(writer)}
    auth_path = bind_run_authorization(auth_base_path, auth)
    live = live_preflight(protocol, auth_path)
    # Runtime imports happen only after offline Jina cache paths are set and
    # after the route/account preflight has completed.
    from wattbot.native.ab_runner import configure_authenticated_jina_cache
    from wattbot.native.production_run import configure_native_environment
    configure_native_environment(ROOT)
    configure_authenticated_jina_cache(ROOT)
    from wattbot.generation.run_budget import RunBudget
    run_budget = RunBudget(ROOT, RUN, auth_path)
    adapter = RunBudgetNativeAdapter(run_budget, {
        'planner': protocol['planner_tag'], 'A': protocol['native_tag'], 'B': protocol['challenger_tag']})
    load_openrouter(ROOT)
    from wattbot.corpus.store import Corpus
    from wattbot.native.kohaku_live import NATIVE_ANSWER_CONTRACT_CLARITY_V1, answer, pipeline, render_native_prompt
    from wattbot.native.submission_run import current_worker_check
    from wattbot.common import digest
    worker = current_worker_check()
    save(RUN / 'WORKER_PREFLIGHT.json', worker)
    limits = WaferLimit(**protocol['limits'])
    adapter.question_id = None
    adapter.current_tag = protocol['planner_tag']
    question_ref = lambda: adapter.question_id
    candidate_ref = lambda: adapter.current_tag
    module, pipe = pipeline(ROOT,
        ROOT / 'outputs/research/linux_migration_20261115/upstream/kohaku',
        ROOT / 'outputs/research/backbone_duel_20261114/kohaku_index',
        adapter, limits, question_ref,
        answer_candidate=candidate_ref, planner_candidate=candidate_ref,
        planner_limits=limits, max_retries=0)
    corpus = Corpus.load(ROOT)
    prompt_rows = []
    prediction_rows = []
    prepared_questions = []
    baseline_run_spend = run_budget.charged(run_budget._read())
    (RUN / 'questions').mkdir(parents=True, exist_ok=True)
    # Phase 1: freeze real planner outputs, local retrieval, and every A/B
    # serialized request for the whole cohort before dispatching any more native
    # answer generations. A question-specific size failure therefore cannot
    # leave a new partial pair after this correction.
    for item in manifest()['questions']:
        q = Question(item['id'], item['question'], item['answer_unit'])
        adapter.begin(q.id, 'planner')
        retrieval = await pipe.retrieve(q.question)
        snippets, evidence_hash = evidence_record(retrieval, corpus)
        a_system, a_user, a_context = render_native_prompt(module, q, retrieval)
        b_system, b_user, b_context = render_native_prompt(module, q, retrieval,
            task_contract=NATIVE_ANSWER_CONTRACT_CLARITY_V1)
        if (a_user != b_user or a_context != b_context or a_system != module.ANSWER_SYSTEM_PROMPT or
                b_system != module.ANSWER_SYSTEM_PROMPT +
                '\n\nTask serialization contract: ' + NATIVE_ANSWER_CONTRACT_CLARITY_V1):
            raise ContractError('A/B prompt difference escaped the frozen Stage 9 treatment')
        planner_queries = list(getattr(retrieval, 'question', ()) or ())
        request_builds = {}
        for arm, system, user in (('A', a_system, a_user), ('B', b_system, b_user)):
            body, reserve = limits.request({'model': MODEL,
                'messages': [{'role': 'system', 'content': system}, {'role': 'user', 'content': user}],
                'temperature': 0, 'reasoning': {'enabled': False}, 'max_tokens': MAX_OUTPUT_TOKENS,
                'provider': {'max_price': {'request': '0'}}})
            guard_bytes, wire_bytes = serialized_request_sizes(body)
            if wire_bytes > limits.max_request_bytes:
                raise ContractError('Actual transport JSON exceeds amended request byte guard')
            request_builds[arm] = {'request_sha256': digest(body),
                'request_guard_utf8_bytes': guard_bytes,
                'request_wire_utf8_bytes': wire_bytes,
                'worst_case_reservation_usd': str(reserve),
                'system_sha256': sha_bytes(system.encode()), 'user_sha256': sha_bytes(user.encode())}
        if request_builds['A']['user_sha256'] != request_builds['B']['user_sha256']:
            raise ContractError('A/B user prompt hash mismatch')
        planner_call = adapter.calls[-1]
        planner_record = {key: planner_call.get(key) for key in
            ('number', 'tag', 'question_id', 'request_hash', 'response_id',
             'actual_cost', 'usage', 'latency_seconds')}
        prompt_row = {'question_id': q.id, 'question_sha256': sha_bytes(q.question.encode()),
            'answer_unit': q.answer_unit, 'planner_queries': planner_queries,
            'planner_request': planner_record,
            'evidence_sha256': evidence_hash, 'retrieved_nodes': snippets,
            'A': request_builds['A'], 'B': request_builds['B'],
            'evidence_identical': True, 'user_message_identical': True,
            'only_system_prompt_changed': request_builds['A']['system_sha256'] != request_builds['B']['system_sha256']}
        prompt_rows.append(prompt_row)
        current_question_path = RUN / 'questions' / (q.id + '.json')
        saved_q = read_json(current_question_path) if current_question_path.exists() else None
        if saved_q is not None and (saved_q.get('evidence_sha256') != evidence_hash or
                saved_q.get('prompt_hashes') != {arm: request_builds[arm]['request_sha256'] for arm in ('A','B')}):
            raise ContractError('Existing question checkpoint differs from frozen retrieval/prompt identity')
        prepared_questions.append({'question': q, 'retrieval': retrieval, 'snippets': snippets,
            'evidence_sha256': evidence_hash, 'planner_queries': planner_queries,
            'system': {'A': a_system, 'B': b_system}, 'user': {'A': a_user, 'B': b_user},
            'context': a_context, 'request_builds': request_builds, 'prompt_row': prompt_row,
            'question_checkpoint_path': current_question_path, 'saved_question_checkpoint': saved_q})

    request_preflight = {'schema': 1, 'run_id': RUN_ID,
        'protocol_sha256': file_hash(RUN / 'protocol.json'),
        'cohort_manifest_sha256': file_hash(RUN / 'FRESH_COHORT_MANIFEST.json'),
        'question_ids': protocol['question_ids'], 'question_count': len(prepared_questions),
        'all_planners_frozen': True, 'all_local_retrieval_complete': True,
        'all_A_B_requests_built': True, 'provider_answer_requests_dispatched': 0,
        'labels_read': False, 'maximum_request_bytes': limits.max_request_bytes,
        'questions': prompt_rows}
    # A completed historical answer is reusable only when its exact request hash
    # matches this amended protocol's freshly rebuilt body.
    expected_hashes = {(prep['question'].id, arm): prep['request_builds'][arm]['request_sha256']
        for prep in prepared_questions for arm in ('A', 'B')}
    for entry in adapter.budget._read()['entries']:
        if entry.get('candidate') in {protocol['native_tag'], protocol['challenger_tag']}:
            arm = 'A' if entry['candidate'] == protocol['native_tag'] else 'B'
            if entry.get('request_hash') != expected_hashes.get((entry.get('question_id'), arm)):
                raise ContractError('Archived native response is incompatible with amended request preflight')
            if entry.get('status') != 'completed':
                raise ContractError('An incomplete native request exists; no retry is authorized')
            response_path = adapter.budget.directory / f"response-{entry['number']:04d}.json"
            if not response_path.is_file():
                raise ContractError('Completed native response archive missing')
            archived_response = read_json(response_path)
            validate_replay_response(entry, archived_response)
            prepared = next(p for p in prepared_questions if p['question'].id == entry['question_id'])
            saved = prepared['saved_question_checkpoint']
            if saved is not None:
                saved_arm = saved.get('arms', {}).get(arm)
                if (not saved_arm or saved_arm.get('request_sha256') != entry['request_hash'] or
                        saved_arm.get('response_id') != archived_response.get('id') or
                        str(saved_arm.get('actual_cost_usd')) != str(entry.get('actual_cost')) or
                        saved_arm.get('usage') != entry.get('usage')):
                    raise ContractError('Historical question checkpoint does not match authenticated RunBudget response')

    # Compute the exact remaining A/B worst-case exposure after every planner
    # and request has been frozen. Per-request reservations use exact serialized
    # body bytes plus fixed framing and maximum output tokens. No answer is sent
    # unless this entire schedule fits all active caps and current headroom.
    current_budget = run_budget._read()
    charged_now = run_budget.charged(current_budget)
    completed = {(entry.get('question_id'), entry.get('candidate'))
        for entry in current_budget['entries'] if entry.get('status') == 'completed'}
    pending_answer_reservations = Decimal('0')
    pending_answer_requests = 0
    for prep in prepared_questions:
        for arm, tag in (('A', protocol['native_tag']), ('B', protocol['challenger_tag'])):
            if (prep['question'].id, tag) not in completed:
                pending_answer_reservations += money(prep['request_builds'][arm]['worst_case_reservation_usd'])
                pending_answer_requests += 1
    shared_now = money(SharedBudget.for_workspace(ROOT).receipt()['remaining_working_dollars'])
    account_now = (money(live['account_available_credit_usd']) -
        max(Decimal('0'), charged_now - baseline_run_spend))
    budget_projection = validate_exact_schedule_budget(charged=charged_now,
        pending=pending_answer_reservations, working_cap=run_budget.cap,
        hard_cap=run_budget.hard_cap, shared_headroom=shared_now,
        account_headroom=account_now)
    request_preflight['budget_projection'] = {
        'pending_answer_requests': pending_answer_requests,
        **budget_projection}
    request_preflight_path = RUN / 'COHORT_REQUEST_PREFLIGHT.json'
    if request_preflight_path.exists():
        if read_json(request_preflight_path) != request_preflight:
            raise ContractError('Cohort request preflight differs from its immutable frozen contents')
    else:
        save(request_preflight_path, request_preflight)

    # Phase 2: only after every question has passed provider/context/byte,
    # evidence, source, and A/B identity checks, dispatch native answers.
    for prep in prepared_questions:
        q = prep['question']
        retrieval = prep['retrieval']
        snippets = prep['snippets']
        evidence_hash = prep['evidence_sha256']
        planner_queries = prep['planner_queries']
        a_system, b_system = prep['system']['A'], prep['system']['B']
        a_user, b_user = prep['user']['A'], prep['user']['B']
        request_builds = prep['request_builds']
        current_question_path = prep['question_checkpoint_path']
        saved_q = prep['saved_question_checkpoint']
        if saved_q is not None:
            # Reuse the immutable completed pair and its original response data;
            # do not issue requests or rewrite the historical q418 checkpoint.
            arms = saved_q['arms']
            prediction_rows.extend(arms[arm] for arm in ('A', 'B'))
            for file_name, rows in (('PROMPT_AND_EVIDENCE_STAGE9_AMENDED.jsonl', prompt_rows),
                                    ('RAW_PREDICTIONS_STAGE9_AMENDED.jsonl', prediction_rows)):
                temp = RUN / (file_name + '.tmp')
                temp.write_text(''.join(json.dumps(row, ensure_ascii=False, sort_keys=True) + '\n' for row in rows),
                    encoding='utf-8')
                temp.replace(RUN / file_name)
            continue
        arms = {}
        for arm, contract in (('A', ''), ('B', NATIVE_ANSWER_CONTRACT_CLARITY_V1)):
            adapter.begin(q.id, arm)
            response = await answer(module, pipe, q, task_contract=contract, retrieval_override=retrieval)
            serialized = serialize_prediction(q, response, arm)
            call = adapter.calls[-1]
            expected_request_hash = request_builds[arm]['request_sha256']
            if call['request_hash'] != expected_request_hash:
                raise ContractError('Actual serialized provider request differs from the frozen prompt preflight')
            arms[arm] = {'question_id': q.id, 'arm': arm,
                'prompt_sha256': sha_bytes((a_system if arm == 'A' else b_system).encode() +
                    (a_user if arm == 'A' else b_user).encode()),
                'request_sha256': call['request_hash'], 'evidence_sha256': evidence_hash,
                'response_id': call['response_id'], 'provider': PROVIDER, 'model': MODEL,
                'usage': call['usage'], 'actual_cost_usd': call['actual_cost'],
                'latency_seconds': call['latency_seconds'], 'replayed': call['replayed'],
                'raw_response': response.get('raw_response'), 'prediction': serialized}
        question_checkpoint = {'question_id': q.id, 'question': q.question,
            'answer_unit': q.answer_unit, 'planner_queries': planner_queries,
            'retrieval_question': getattr(retrieval, 'question', None),
            'evidence_sha256': evidence_hash, 'retrieved_nodes': snippets,
            'prompt_hashes': {arm: request_builds[arm]['request_sha256'] for arm in ('A','B')},
            'arms': arms, 'completed_at': datetime.now(timezone.utc).isoformat()}
        if current_question_path.exists():
            raise ContractError('A question checkpoint appeared during single-writer execution')
        save(current_question_path, question_checkpoint)
        prediction_rows.extend(arms[arm] for arm in ('A','B'))
        # Write JSONL snapshots atomically after every paired question.
        for file_name, rows in (('PROMPT_AND_EVIDENCE_STAGE9_AMENDED.jsonl', prompt_rows),
                                ('RAW_PREDICTIONS_STAGE9_AMENDED.jsonl', prediction_rows)):
            temp = RUN / (file_name + '.tmp')
            temp.write_text(''.join(json.dumps(row, ensure_ascii=False, sort_keys=True) + '\n' for row in rows),
                encoding='utf-8')
            temp.replace(RUN / file_name)
    if len(prediction_rows) != 40:
        raise ContractError('Stage 9 A/B prediction set is incomplete')
    if not (RUN / 'RAW_PREDICTIONS_STAGE9_AMENDED.jsonl').is_file() or not (RUN / 'PROMPT_AND_EVIDENCE_STAGE9_AMENDED.jsonl').is_file():
        raise ContractError('Amended frozen prediction and prompt artifacts were not written')
    freeze = {'schema': 1, 'run_id': RUN_ID, 'question_ids': protocol['question_ids'],
        'prediction_count': len(prediction_rows), 'arm_counts': {'A': 20, 'B': 20},
        'raw_predictions_sha256': file_hash(RUN / 'RAW_PREDICTIONS_STAGE9_AMENDED.jsonl'),
        'prompt_and_evidence_sha256': file_hash(RUN / 'PROMPT_AND_EVIDENCE_STAGE9_AMENDED.jsonl'),
        'labels_accessed': False, 'frozen_at': datetime.now(timezone.utc).isoformat()}
    freeze_path = RUN / 'PREDICTION_FREEZE.json'
    if freeze_path.exists() and read_json(freeze_path) != freeze:
        raise ContractError('Prediction freeze already exists and differs')
    if not freeze_path.exists(): save(freeze_path, freeze)
    # Labels are accessed only after a complete immutable prediction freeze.
    import pandas as pd
    scorer_path = ROOT / 'Score.py'
    if file_hash(scorer_path) != protocol['scorer_sha256']:
        raise ContractError('Official scorer changed after prediction freeze')
    spec = importlib.util.spec_from_file_location('wattbot_official_score_stage9', scorer_path)
    scorer = importlib.util.module_from_spec(spec); spec.loader.exec_module(scorer)
    labels = pd.read_csv(ROOT / 'data/raw/train_QA.csv', dtype=str)
    labels = labels[labels['id'].isin(protocol['question_ids'])].copy()
    if len(labels) != 20 or set(labels['id']) != set(protocol['question_ids']):
        raise ContractError('Authorized development scoring subset is incomplete or duplicated')
    scores = {}
    prediction_frames = {}
    for arm in ('A','B'):
        rows=[]
        for record in prediction_rows:
            if record['arm'] != arm: continue
            sub=record['prediction']['submission']; blank=str(sub.get('answer_value','')).strip().casefold()=='is_blank'
            rows.append({'id':record['question_id'],'answer_value':sub.get('answer_value'),
                'answer_unit':sub.get('answer_unit'),'ref_id':sub.get('ref_id'),
                'explanation':sub.get('explanation') or 'Native Kohaku answer',
                'ref_url':'is_blank' if blank else '',
                'supporting_materials':'is_blank' if blank else ''})
        frame=pd.DataFrame(rows);prediction_frames[arm]=frame
        frame.to_csv(RUN/f'NATIVE_PREDICTIONS_{arm}.csv',index=False,encoding='utf-8-sig')
        official=scorer.score(labels.copy(),frame.copy(),'id',verbose=False)
        target=labels.set_index('id');pred=frame.set_index('id');bits=[];prf=[]
        for qid in protocol['question_ids']:
            bits.append((qid,scorer.row_bits(target.loc[qid],pred.loc[qid])))
            prf.append((qid,scorer.ref_prf(target.loc[qid]['ref_id'],pred.loc[qid]['ref_id'])))
        scores[arm]={'official_score':official,'correct':sum(bool(b['val']) for _,b in bits),
            'accuracy':sum(bool(b['val']) for _,b in bits)/20,
            'citation_precision':sum(x[0] for _,x in prf)/20,
            'citation_recall':sum(x[1] for _,x in prf)/20,
            'citation_f1':sum(x[2] for _,x in prf)/20,
            'na_component':sum(float(b['na']) for _,b in bits)/20,
            'false_abstentions':sum(scorer.is_blank(pred.loc[qid]['answer_value']) and
                not scorer.is_blank(target.loc[qid]['answer_value']) for qid in protocol['question_ids']),
            'incorrect_nonblank':sum(not scorer.is_blank(pred.loc[qid]['answer_value']) and
                not bool(next(b['val'] for i,b in bits if i==qid)) for qid in protocol['question_ids'])}
    pairs=[]
    a_df=prediction_frames['A'].set_index('id');b_df=prediction_frames['B'].set_index('id');target=labels.set_index('id')
    for qid in protocol['question_ids']:
        ab=scorer.row_bits(target.loc[qid],a_df.loc[qid]);bb=scorer.row_bits(target.loc[qid],b_df.loc[qid])
        af=scorer.ref_prf(target.loc[qid]['ref_id'],a_df.loc[qid]['ref_id']);bf=scorer.ref_prf(target.loc[qid]['ref_id'],b_df.loc[qid]['ref_id'])
        a_val=str(a_df.loc[qid]['answer_value']);b_val=str(b_df.loc[qid]['answer_value'])
        pairs.append({'question_id':qid,'ground_truth':target.loc[qid]['answer_value'],
            'A_answer':a_val,'B_answer':b_val,'A_citations':a_df.loc[qid]['ref_id'],
            'B_citations':b_df.loc[qid]['ref_id'],'A_correct':bool(ab['val']),'B_correct':bool(bb['val']),
            'A_citation_f1':af[2],'B_citation_f1':bf[2],
            'A_false_abstention':scorer.is_blank(a_val) and not scorer.is_blank(target.loc[qid]['answer_value']),
            'B_false_abstention':scorer.is_blank(b_val) and not scorer.is_blank(target.loc[qid]['answer_value']),
            'paired_result':'B_WIN' if (.75*float(bb['val'])+.20*float(bb['ref'])+.05*float(bb['na']))>(.75*float(ab['val'])+.20*float(ab['ref'])+.05*float(ab['na'])) else
                ('A_WIN' if (.75*float(ab['val'])+.20*float(ab['ref'])+.05*float(ab['na']))>(.75*float(bb['val'])+.20*float(bb['ref'])+.05*float(bb['na'])) else 'TIE')})
    pd.DataFrame(pairs).to_csv(RUN/'PAIRED_SCORES.csv',index=False,encoding='utf-8-sig')
    save(RUN/'OFFICIAL_SCORE.json',{'scorer_sha256':file_hash(scorer_path),
        'prediction_freeze_sha256':file_hash(freeze_path),'question_ids':protocol['question_ids'],
        'labels_read_after_prediction_freeze':True,'scores':scores,
        'paired':{'B_wins':sum(p['paired_result']=='B_WIN' for p in pairs),
            'A_wins':sum(p['paired_result']=='A_WIN' for p in pairs),
            'ties':sum(p['paired_result']=='TIE' for p in pairs)},'pairs':pairs})
    save(RUN/'BUDGET_LEDGER.json',{'run_budget':run_budget.receipt(),
        'physical_requests':run_budget._read()['entries'], 'live_preflight_sha256':file_hash(RUN/'live_preflight.json'),
        'old_unresolved_timeout_reservations_preserved':True})
    receipt={'schema':1,'run_id':RUN_ID,'status':'COMPLETED_AND_SCORED',
        'protocol_sha256':file_hash(RUN/'protocol.json'),'cohort_manifest_sha256':file_hash(RUN/'FRESH_COHORT_MANIFEST.json'),
        'frozen_challenger_manifest_sha256':file_hash(ROOT/'outputs/research/stage9_answer_contract_repair/FROZEN_CHALLENGER.json'),
        'prediction_freeze_sha256':file_hash(freeze_path),'raw_predictions_sha256':file_hash(RUN/'RAW_PREDICTIONS_STAGE9_AMENDED.jsonl'),
        'actual_provider_requests':len(run_budget._read()['entries']),'actual_charges_usd':run_budget.receipt()['charged_dollars'],
        'shared_budget_at_preflight_usd':live['shared_remaining_working_capacity_usd'],
        'scores':scores,'paid_inference':True,'proof_calls':0}
    save(RUN/'RUN_RECEIPT.json',receipt)
    return receipt


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('command', choices=('prepare','execute'))
    args = parser.parse_args()
    if args.command == 'prepare':
        protocol = run_protocol()
        writer = make_writer_receipt()
        receipt = write_offline_validation(protocol)
        print(json.dumps({'protocol_sha256':file_hash(RUN/'protocol.json'),
            'cohort_manifest_sha256':file_hash(RUN/'FRESH_COHORT_MANIFEST.json'),
            'offline_validation':receipt,'writer_receipt':str(writer)},indent=2))
    else:
        print(json.dumps(asyncio.run(run_paid()),indent=2))


if __name__ == '__main__':
    main()

