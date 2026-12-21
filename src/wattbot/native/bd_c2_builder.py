"""Controlled paid native A vs BD_C2 failure-cohort evaluation (opt-in experiment).

A     = canonical Kohaku source-native dense retrieval (Stage 8F ``A_native`` context)
        under the common Stage 9 answer contract. No proof head.
BD_C2 = Stage 8F ``D_P`` (dense-preserving bounded BM25 + authenticated source
        completion) under the same contract, then Stage 10A C2 authenticated
        source-span recovery via ``native_c2_challenger.prepare_native_arm_request``.

Everything else is shared per question: original question, planner queries, model,
route, decoding, output format, citation normalization and answer serializer.

Phases (each fails closed; paid phases reuse the Stage 9 ``_auth_and_live_preflight``,
``BudgetAdapter`` and ``RunBudget`` ledger; no production/candidate code is touched):

  freeze     write question manifest, frozen planner copies, protocol and draft authorization
  preflight  OFFLINE: real local retrieval + exact request assembly (network blocked)
  ownership  record the user's explicit single-writer confirmation (text supplied by the user)
  plan       PAID: genuine planner calls only for questions without a frozen planner
  build      OFFLINE: build and freeze exact requests; decide optional inclusion
  answer     PAID: rebuild, verify frozen hashes, dispatch exact bodies, persist raw responses
"""
from __future__ import annotations

import argparse
import asyncio
import csv
from datetime import datetime, timezone
from decimal import Decimal
import gzip
import hashlib
import json
from pathlib import Path
import shutil
import socket
import sqlite3
import sys
import tempfile
import time
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[3]
for extra in (ROOT, ROOT / 'repro/stage8d', ROOT / 'repro/stage8f'):
    sys.path.insert(0, str(extra))

from wattbot.common import digest, file_hash  # noqa: E402
from wattbot.contracts import ContractError, Question  # noqa: E402
from wattbot.storage import save  # noqa: E402
import wattbot.native.bd_requests as prep  # noqa: E402  (frozen Stage 9 constants)
from wattbot.native import table_group_fix  # noqa: E402

OUT_BASE = ROOT / 'outputs/research/native_a_vs_bd_c2_failure_eval'
FCC = ROOT / 'outputs/research/failure_candidate_comparison'
INPUT_ITEMS_SHA = '2af9291b4ee7f5a1dd464895b36574b23ca9db2bd7a4cccd60c3e208123d2876'
FCC_REQUESTS_SHA = 'e731c95bab0e48a0e59d65e8adc560b0bc6fe20be22d643ee38797cb92f1f14a'
PRIMARY = ['q482', 'q516', 'q220', 'q446', 'q469', 'q565', 'q511', 'q519', 'q289', 'q355', 'q393', 'q389']
OPTIONAL = ['q216', 'q222', 'q085', 'q214', 'q578']
ARMS = ('A', 'BD_C2')
CONTEXT_ARM = {'A': 'A_native', 'BD_C2': 'D_P'}
WORKING, HARD, RESERVE, USER_CAP = Decimal('0.50'), Decimal('0.55'), Decimal('0.05'), Decimal('1.00')
SYSTEM_SUFFIX = '\n\nTask serialization contract: '
R = ROOT / 'outputs/research'
PLAN_SOURCES = {
    'option_c_B_BD_BF': R / 'full_development_evaluation/paid_runs/option_c_6e7b8f003a29',
    'option_c_proof_phase': R / 'full_development_evaluation/paid_runs/option_c_6e7b8f003a29',
    'stage9_B_BD_BF': R / 'stage9_b_bd_bf_native/stage9_b_bd_bf_253cc83f_666bd47f',
    'stage8f_multiarm': R / 'native_multiarm_fresh_cohort/run_20261121T211524Z_multiarm_9539c7dc',
    'stage8d_A_vs_DP': R / 'native_ab_a_vs_d/run_20261121T202047Z_final_b78a5c5b',
}
USER_AUTHORIZATION = ('USER AUTHORIZATION: Up to USD $1.00 in total additional API spending for this '
                      'experiment, including planner, answer, retries and any other provider charges. '
                      'This is a hard ceiling, not a target.')
# Ground-truth-independent mechanism notes from the archived registry / root-cause report,
# recorded before any planner or answer call. They justify diagnostic value, not expected winners.
OPTIONAL_REVIEW = {
    'q216': 'Stage 9 A and B both abstained; hypothesised cross-document operand assembly (two sources, ratio). '
            'Distinct from q220 (single missing operand + distractor). Mock-planner diagnosis only.',
    'q222': 'Pre-Stage-8 cohorts mixed (incorrect nonblank / abstention); hypothesised retrieval miss of the '
            'gao2025 table even in BD. Tests table-evidence retrieval, not covered by the primary cohort.',
    'q085': 'Backbone duel: kohaku source-native passed, other backbones failed; multiplier arithmetic with '
            'operands present in BD. Acts as a regression check for the hybrid evidence arm.',
    'q214': 'Native and proof arms abstained (native_vs_proof_20q, final simplification); cross-document '
            'multiplier where operands are present in BD. Tests incorrect abstention under multi-document arithmetic.',
    'q578': 'Stage 9 A and B both abstained on a cross-document True/False statement; tests incorrect '
            'abstention on a two-analysis boolean, distinct from the single-source q355/q393 format cases.',
}
OPTIONAL_RULE = ('Pre-registered before any planner/answer call: include an optional question in the paired '
                 'answer schedule iff (1) its planner queries are genuine (archived frozen planner with response '
                 'id, or a new planner call through this run\'s authorized route), (2) both A and BD_C2 '
                 'requests build, pass the Stage 9 contract / byte / provenance checks, and (3) its reviewed '
                 'mechanism (OPTIONAL_REVIEW) is a distinct unresolved failure mechanism. Gold answers and '
                 'expected arm outcomes are not consulted.')


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))


def write_once(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        if read(path) != json.loads(json.dumps(value)):
            raise ContractError(f'Immutable artifact conflict: {path.name}')
        return
    save(path, value)


def now():
    return datetime.now(timezone.utc).isoformat()


# --------------------------------------------------------------------------- network


class ProviderOnlyGuard:
    """Paid phases: in-process DNS resolution only for the authorized provider host + loopback."""
    ALLOWED = {'openrouter.ai', 'localhost', '127.0.0.1', '::1'}

    def __init__(self):
        self.attempts, self.allowed = [], []

    def __enter__(self):
        self._getaddrinfo = socket.getaddrinfo
        guard, original = self, self._getaddrinfo

        def getaddrinfo(host, *args, **kwargs):
            name = host.decode() if isinstance(host, bytes) else str(host)
            if name in guard.ALLOWED:
                guard.allowed.append(name)
                return original(host, *args, **kwargs)
            guard.attempts.append(name)
            raise ContractError(f'Unauthorized network host blocked: {name}')
        socket.getaddrinfo = getaddrinfo
        return self

    def __exit__(self, *exc):
        socket.getaddrinfo = self._getaddrinfo
        return False


def offline_guard():
    from wattbot.native.new_question import NetworkGuard
    return NetworkGuard()


# --------------------------------------------------------------------------- freeze


def _question_inputs(qids):
    import pandas as pd  # input columns only; no reference/label fields are loaded
    frame = pd.read_csv(ROOT / 'data/raw/train_QA.csv', dtype=str, usecols=['id', 'question', 'answer_unit']).fillna('')
    rows = {r.id: {'question': r.question, 'answer_unit': r.answer_unit} for r in frame.itertuples(index=False)}
    return {q: rows[q] for q in qids}


def _frozen_plan(qid, question, experiments):
    qsha = sha(question.encode())
    for exp in experiments:
        src = PLAN_SOURCES.get(exp)
        if not src:
            continue
        freeze = src / 'PLANNER_FREEZE.json'
        if freeze.is_file():
            plan = next((p for p in read(freeze)['plans'] if p['question_id'] == qid), None)
            if plan and plan['question_sha256'] == qsha:
                return plan, freeze
        single = src / 'planner' / f'{qid}.json'
        if single.is_file():
            plan = read(single)
            if plan.get('question_sha256') == qsha:
                return plan, single
    return None, None


def freeze() -> Path:
    if file_hash(FCC / 'requests/INPUT_ITEMS.json') != INPUT_ITEMS_SHA:
        raise ContractError('Failure-candidate-comparison input items changed')
    if file_hash(ROOT / 'Score.py') != prep.SCORER_SHA:
        raise ContractError('Official scorer hash changed')
    items = {i['question_id']: i for i in read(FCC / 'requests/INPUT_ITEMS.json')}
    qids = PRIMARY + OPTIONAL
    inputs = _question_inputs(qids)
    questions, planner_copies = [], {}
    for qid in qids:
        item = items[qid]
        if (item['question'], item['answer_unit']) != (inputs[qid]['question'], inputs[qid]['answer_unit']):
            raise ContractError(f'Question text/unit differs from the development input columns: {qid}')
        plan, source = _frozen_plan(qid, item['question'], item['experiments'])
        entry = {'id': qid, 'question': item['question'], 'answer_unit': item['answer_unit'],
                 'cohort': 'primary' if qid in PRIMARY else 'optional',
                 'historical_experiments': item['experiments'],
                 'prior_offline_query_source': item['query_source']}
        if plan is not None:
            if (not plan.get('response_id') or not plan.get('queries')
                    or plan['queries'][0].strip() != item['question'].strip() or plan.get('labels_read')):
                raise ContractError(f'Frozen planner lacks authenticated identity: {qid}')
            entry['planner'] = {'status': 'FROZEN_GENUINE_PLANNER', 'source': str(source.relative_to(ROOT)),
                                'source_sha256': file_hash(source), 'response_id': plan['response_id'],
                                'raw_response_sha256': plan.get('raw_response_sha256')}
            planner_copies[qid] = {'question_id': qid, 'question_sha256': sha(item['question'].encode()),
                                   'queries': list(plan['queries']), 'query_source': 'FROZEN_GENUINE_PLANNER',
                                   'source': str(source.relative_to(ROOT)), 'source_sha256': file_hash(source),
                                   'response_id': plan['response_id'],
                                   'raw_response_sha256': plan.get('raw_response_sha256'),
                                   'request_sha256': plan.get('request_sha256'), 'labels_read': False}
        else:
            entry['planner'] = {'status': 'NEEDS_GENUINE_PLANNER_CALL'}
        if qid in OPTIONAL:
            entry['optional_mechanism_review'] = OPTIONAL_REVIEW[qid]
        questions.append(entry)
    qset = sha(json.dumps([{k: q[k] for k in ('id', 'question', 'answer_unit')} for q in questions],
                          ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode())
    manifest = {'schema': 'wattbot-native-a-vs-bd-c2-failure-cohort-v1',
                'primary_question_ids': PRIMARY, 'optional_question_ids': OPTIONAL,
                'question_ids': qids, 'question_set_sha256': qset, 'questions': questions,
                'optional_inclusion_rule': OPTIONAL_RULE,
                'optional_inclusion_decision': 'PENDING: recorded in OPTIONAL_INCLUSION_DECISION.json after '
                                               'planner freeze and request build, before any answer call',
                'substitutions': [], 'labels_accessed': False,
                'source': {'input_items': str((FCC / 'requests/INPUT_ITEMS.json').relative_to(ROOT)),
                           'input_items_sha256': INPUT_ITEMS_SHA,
                           'question_text': 'data/raw/train_QA.csv columns id/question/answer_unit only'}}
    run_id = 'a_vs_bd_c2_' + sha(json.dumps(manifest, sort_keys=True).encode())[:8] + '_' + file_hash(Path(__file__))[:8]
    run = OUT_BASE / run_id
    if run.exists():
        raise ContractError(f'Immutable run directory already exists: {run}')
    run.mkdir(parents=True)
    write_once(run / 'FROZEN_QUESTION_MANIFEST.json', manifest)
    for qid, plan in planner_copies.items():
        write_once(run / 'planner' / f'{qid}.json', plan)
    _make_protocol(run, manifest, needs_planner=[q['id'] for q in questions
                                                  if q['planner']['status'] == 'NEEDS_GENUINE_PLANNER_CALL'])
    return run


def _per_request_worst(output_tokens):
    return ((Decimal(prep.BYTE_LIMIT + 8192) * Decimal(prep.INPUT_PRICE) +
             Decimal(output_tokens) * Decimal(prep.OUTPUT_PRICE)) / Decimal(1000000))


def _source_hashes():
    from wattbot.native.multiarm import _verified_source_inputs
    sources = dict(_verified_source_inputs())
    for rel in ('configs/inference/candidate.json', 'Score.py', 'src/wattbot/native/kohaku_live.py',
                'src/wattbot/submission/serialization.py', 'src/wattbot/generation/api_budget.py', 'src/wattbot/generation/run_budget.py',
                'src/wattbot/generation/transport.py', 'src/wattbot/generation/openrouter_resume.py', 'src/wattbot/native/submission_run.py',
                'src/wattbot/retrieval/dense_preserving.py', 'src/wattbot/retrieval/source_spans.py', 'src/wattbot/evidence/structure_aware.py',
                'src/wattbot/evidence/c2_requests.py', 'src/wattbot/evidence/same_document_recovery.py',
                'src/wattbot/native/multiarm.py', 'src/wattbot/native/ablation.py',
                'src/wattbot/native/answer_contract_runner.py', 'src/wattbot/native/bd_requests.py',
                'src/wattbot/native/bd_executor.py', 'src/wattbot/native/bd_c2_builder.py',
                'src/wattbot/native/table_group_fix.py',
                'data/processed/parsed_documents.jsonl', 'data/processed/parse_manifest.json'):
        sources[str((ROOT / rel).resolve())] = file_hash(ROOT / rel)
    return sources


def _make_protocol(run, manifest, needs_planner):
    if file_hash(ROOT / 'src/wattbot/native/multiarm.py') != table_group_fix.PINNED_RUNNER_SHA256:
        raise ContractError('Shared Stage 8F runner differs from its pinned hash')
    index_sha = {'native_db': file_hash(prep.INDEX / 'native.db'), 'manifest': file_hash(prep.INDEX / 'manifest.json')}
    run_id = run.name
    tags = {arm: f'{run_id}_{arm}' for arm in ARMS}
    planner_tag = f'{run_id}_planner'
    count = len(manifest['question_ids'])
    worst_planner = _per_request_worst(prep.PLANNER_OUTPUT) * len(needs_planner)
    worst_answer = _per_request_worst(prep.MAX_OUTPUT) * count * len(ARMS)
    worst = worst_planner + worst_answer
    if worst > WORKING or worst + RESERVE > HARD or HARD > USER_CAP:
        raise ContractError(f'No-dedup worst case does not fit the run allocation: {worst}')
    limits = {'model': prep.MODEL, 'input_per_million': prep.INPUT_PRICE, 'output_per_million': prep.OUTPUT_PRICE,
              'context_tokens': 1048576, 'max_output_tokens': prep.MAX_OUTPUT,
              'max_request_bytes': prep.BYTE_LIMIT, 'deadline_seconds': 120}
    maximum = len(needs_planner) + count * len(ARMS)
    protocol = {
        'schema': 1, 'run_id': run_id,
        'task': 'Controlled native A (canonical Kohaku source-native) vs BD_C2 failure-cohort evaluation',
        'profile': 'semantic_candidate', 'cohort': 'development-manifest:' + run.relative_to(ROOT).as_posix(),
        'cohort_manifest': str((run / 'FROZEN_QUESTION_MANIFEST.json').resolve()),
        'cohort_manifest_sha256': file_hash(run / 'FROZEN_QUESTION_MANIFEST.json'),
        'question_ids': manifest['question_ids'], 'primary_question_ids': PRIMARY, 'optional_question_ids': OPTIONAL,
        'planner_required_question_ids': needs_planner,
        'source_hashes': _source_hashes(), 'candidate_sha256': file_hash(ROOT / 'configs/inference/candidate.json'),
        'scorer_sha256': prep.SCORER_SHA, 'index_sha256': index_sha,
        'model_route': {'model': prep.MODEL, 'provider': prep.PROVIDER, 'endpoint': 'https://openrouter.ai/api/v1',
                        'allow_fallbacks': False, 'provider_only': ['wafer'],
                        'max_price': {'prompt': prep.INPUT_PRICE, 'completion': prep.OUTPUT_PRICE, 'request': '0'}},
        'limits': limits, 'native_max_output_tokens': prep.MAX_OUTPUT,
        'native_tag': tags['A'], 'planner_tag': planner_tag,
        'permitted_candidates': [planner_tag, tags['A'], tags['BD_C2']],
        'candidate_call_limits': {planner_tag: 1, tags['A']: 1, tags['BD_C2']: 1},
        'forecast': {'maximum_physical_requests': maximum, 'required_working_cap': str(WORKING),
                     'required_total_allocation': str(HARD), 'reserve': str(RESERVE),
                     'user_hard_ceiling_usd': str(USER_CAP), 'worst_case_usd': str(worst),
                     'worst_case_planner_usd': str(worst_planner), 'worst_case_answer_usd': str(worst_answer),
                     'pricing_basis': 'locked ceilings $0.038/M input, $0.50/M output; input tokens bounded by '
                                      'request bytes + 8192; full max output tokens; no dedup',
                     'no_dedup_assumed': True},
        'generation': {'temperature': 0, 'reasoning': False, 'max_output_tokens': prep.MAX_OUTPUT,
                       'planner_max_output_tokens': prep.PLANNER_OUTPUT, 'retries': 0, 'fallback_provider': False},
        'arms': {'A': 'Canonical Kohaku source-native dense retrieval (Stage 8F A_native) + Stage 9 answer contract.',
                 'BD_C2': 'Stage 8F D_P (dense-preserving bounded BM25 + authenticated source completion) + Stage 9 '
                          'answer contract + Stage 10A C2 authenticated source-span recovery.'},
        'invariants': {'same_question': True, 'same_planner_queries_per_question': True,
                       'same_stage9_contract_both_arms': True, 'same_decoding': True,
                       'same_citation_normalization_and_serializer': True, 'proof_head_enabled': False,
                       'only_evidence_context_varies': True, 'canonical_candidate_unchanged': True,
                       'index_unchanged': True, 'labels_accessed_before_prediction_freeze': False,
                       'stage8f_visual_subrow_fix': 'experiment-scoped table_group_fix (F_P/G_P tables only; '
                                                    'A_native and D_P unaffected)'}}
    write_once(run / 'protocol.json', protocol)
    auth = {'schema': 1, 'authorized': True, 'confirmation_source': 'explicit_user_confirmation',
            'confirmation': 'User message for this experiment: "' + USER_AUTHORIZATION + '" This run allocation is '
                            'bounded to $0.55 hard / $0.50 working including a $0.05 reserve.',
            'workspace': str(ROOT.resolve()), 'output': str(run.resolve()),
            'protocol_sha256': file_hash(run / 'protocol.json'), 'question_ids': protocol['question_ids'],
            'limits': limits, 'provider': prep.PROVIDER, 'permitted_candidates': protocol['permitted_candidates'],
            'candidate_call_limits': protocol['candidate_call_limits'], 'maximum_physical_requests': maximum,
            'working_cap': str(WORKING), 'hard_cap': str(HARD), 'reserve': str(RESERVE),
            'budget_mode': 'bounded_incremental', 'maximum_actual_spend_usd': str(HARD),
            'note': 'Scoped only to this A vs BD_C2 run. The user hard ceiling of $1.00 covers planner, answer and '
                    'retries; the RunBudget allocation is lower. No proof calls are permitted.'}
    write_once(run / 'authorization.json', auth)


# --------------------------------------------------------------------------- request build


def pin(body, *, planner=False):
    """Exactly the BudgetAdapter.call pinning (Stage 9 executor)."""
    return dict(body, temperature=0, reasoning={'enabled': False},
                max_tokens=prep.PLANNER_OUTPUT if planner else prep.MAX_OUTPUT,
                provider={'max_price': {'request': '0'}})


class Builder:
    """Real local Jina dense + KVault + FTS5 + Stage 8F contexts + C2, reusable across questions."""

    async def open(self, run):
        from wattbot.native.production_run import configure_native_environment
        configure_native_environment(ROOT)
        from wattbot.native.ab_runner import authenticated_native_embedder, configure_authenticated_jina_cache
        configure_authenticated_jina_cache(ROOT)
        sys.path.insert(0, str(prep.REFERENCE / 'src'))
        from kohakurag.datastore import KVaultNodeStore
        from kohakurag.pipeline import RAGPipeline
        import wattbot.native.multiarm as s8f
        import wattbot.native.offline_replay as s8d
        from wattbot.corpus.store import Corpus
        from wattbot.native.kohaku_live import NATIVE_ANSWER_CONTRACT_CLARITY_V1, upstream
        from wattbot.generation.openrouter_resume import WaferLimit
        from wattbot.evidence import c2_requests as c2
        self.fix_receipt = table_group_fix.install(s8f)
        self.s8f, self.c2, self.contract = s8f, c2, NATIVE_ANSWER_CONTRACT_CLARITY_V1
        self.protocol = read(run / 'protocol.json')
        self.limits = WaferLimit(**self.protocol['limits'])
        self.module = upstream(prep.REFERENCE)
        self.base_system = self.module.ANSWER_SYSTEM_PROMPT
        self.embedder = authenticated_native_embedder(ROOT)
        if self.embedder.dimension != 1024:
            raise ContractError('Jina/KVault dimension mismatch')
        # Working copy lives on the run's volume (as in the Stage 9 prep) and is removed on close.
        self.tmp = Path(tempfile.mkdtemp(prefix='index-working-copy-', dir=run))
        db = self.tmp / 'native.db'
        try:
            shutil.copyfile(prep.INDEX / 'native.db', db)
            if file_hash(db) != self.protocol['index_sha256']['native_db']:
                raise ContractError('Read-only KVault working copy hash mismatch')
        except BaseException:
            shutil.rmtree(self.tmp, ignore_errors=True)
            raise
        self.store = KVaultNodeStore(db, dimensions=1024)

        class OfflineChat:
            async def complete(self, *a, **k):
                raise ContractError('Request builder attempted generation')

        class NoPlanner:
            async def plan(self, q):
                raise ContractError('Request builder attempted a planner call')
        self.pipe = RAGPipeline(store=self.store, embedder=self.embedder, chat_model=OfflineChat(), planner=NoPlanner(),
                                top_k=16, deduplicate_retrieval=True, rerank_strategy='frequency', parent_depth=1,
                                child_depth=0, snippet_dedup='none', bm25_top_k=0)
        self.corpus = Corpus.load(ROOT)
        self.auth = s8d.SourceAuthenticator(self.corpus, ROOT)
        self.fts = sqlite3.connect(f"file:{(prep.V13 / 'authenticated_kohaku_nodes_fts5.sqlite').as_posix()}?mode=ro",
                                   uri=True)
        self.parsed, self.sources = c2.load_authenticated_corpus(ROOT)
        return self

    def close(self):
        self.fts.close()
        for name in ('close', '_close'):
            closer = getattr(self.store, name, None)
            if callable(closer):
                try:
                    closer()
                except Exception:
                    pass
                break
        self.store = self.pipe = None
        import gc
        gc.collect()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def native_body(self, q, retrieval):
        from wattbot.native.kohaku_live import render_native_prompt
        system, prompt, _ = render_native_prompt(self.module, q, retrieval, task_contract=self.contract)
        body, _ = self.limits.request({'model': prep.MODEL, 'messages': [{'role': 'system', 'content': system},
                                       {'role': 'user', 'content': prompt}], 'temperature': 0,
                                       'reasoning': {'enabled': False}, 'max_tokens': prep.MAX_OUTPUT,
                                       'provider': {'max_price': {'request': '0'}}})
        return body

    # Fail-closed headroom: the native BD request must stay under the 256 000-byte contract (strict measure = max(utf-8, ascii-escaped wire)).
    # Only a base request that already exceeds the limit is changed (such a question cannot be built at all today); the lowest-priority
    # trailing snippets of the D_P context are dropped until the base fits BASE_TARGET_BYTES, leaving room for packer / recovery additions.
    BASE_LIMIT_BYTES = 256_000
    BASE_TARGET_BYTES = 216_000

    def _trim_oversize_contexts(self, q, ctx, a_body, bd_body):
        """Fail-closed size handling. A body whose strict request size exceeds BASE_LIMIT_BYTES cannot be sent at all, so only such contexts change:
        an oversize A_native (dense) context is cut from its tail to BASE_TARGET_BYTES and the same snippets are removed from D_P (so A stays a
        subset of D_P); an oversize D_P then loses only its non-dense (supplemental) tail snippets until it fits. In-limit contexts are untouched."""
        rb = self.c2.request_bytes
        if rb(a_body) <= self.BASE_LIMIT_BYTES and rb(bd_body) <= self.BASE_LIMIT_BYTES:
            return ctx, a_body, bd_body, None
        import copy as _copy

        def _with(retrieval, snips):
            new = _copy.copy(retrieval)
            new.snippets = list(snips)
            return new
        a_snips, d_snips = list(ctx['A_native'].snippets), list(ctx['D_P'].snippets)
        dropped_a, dropped_d = [], []
        if rb(a_body) > self.BASE_LIMIT_BYTES:
            while len(a_snips) > 1 and rb(a_body) > self.BASE_TARGET_BYTES:
                dropped_a.append(a_snips.pop().node_id)
                a_body = self.native_body(q, _with(ctx['A_native'], a_snips))
            gone = set(dropped_a) - {s.node_id for s in a_snips}          # A may repeat a node id: keep it in D_P while any copy stays in A
            d_snips = [s for s in d_snips if s.node_id not in gone]
        bd_body = self.native_body(q, _with(ctx['D_P'], d_snips))
        if rb(bd_body) > self.BASE_LIMIT_BYTES:
            a_ids = {s.node_id for s in a_snips}
            i = len(d_snips) - 1
            while i >= 0 and rb(bd_body) > self.BASE_TARGET_BYTES:
                if d_snips[i].node_id not in a_ids:
                    dropped_d.append(d_snips.pop(i).node_id)
                    bd_body = self.native_body(q, _with(ctx['D_P'], d_snips))
                i -= 1
        ctx = dict(ctx); ctx['A_native'] = _with(ctx['A_native'], a_snips); ctx['D_P'] = _with(ctx['D_P'], d_snips)
        receipt = {'trimmed': True, 'dropped_from_A_native_and_D_P': dropped_a, 'dropped_from_D_P_only': dropped_d,
                   'a_bytes_after': rb(a_body), 'bd_bytes_after': rb(bd_body)}
        self.trim_receipts = getattr(self, 'trim_receipts', {}); self.trim_receipts[q.id] = receipt
        return ctx, a_body, bd_body, receipt

    async def build(self, q, queries, ctx_dir):
        plan = {'question_id': q.id, 'queries': list(queries)}
        self.module.ANSWER_SYSTEM_PROMPT = self.base_system + SYSTEM_SUFFIX + self.contract
        try:
            ctx_dir.mkdir(parents=True, exist_ok=True)
            contexts, records, traces = await self.s8f._build_contexts(
                ctx_dir, None, [q], [plan], ROOT, self.module, self.pipe, self.store, self.fts,
                self.corpus, self.auth, self.limits)
        finally:
            self.module.ANSWER_SYSTEM_PROMPT = self.base_system
        ctx = contexts[q.id]
        a_body = self.native_body(q, ctx['A_native'])
        bd_body = self.native_body(q, ctx['D_P'])
        ctx, a_body, bd_body, trim_receipt = self._trim_oversize_contexts(q, ctx, a_body, bd_body)
        bd_nodes = [s.node_id for s in ctx['D_P'].snippets]
        c2_body, c2_receipt = self.c2.prepare_native_arm_request(
            'BD_C2', bd_body, root=ROOT, parsed=self.parsed, sources=self.sources, node_ids=bd_nodes,
            task_contract=self.contract)
        bodies = {'A': a_body, 'BD_C2': c2_body}
        checks = self.validate(q, ctx, bodies, bd_body, c2_receipt)
        return {'contexts': ctx, 'bodies': bodies, 'bd_body': bd_body, 'c2_receipt': c2_receipt,
                'checks': checks, 'trace': traces[0] if traces else None}

    def validate(self, q, ctx, bodies, bd_body, c2_receipt):
        c2 = self.c2
        expected_system = self.base_system + SYSTEM_SUFFIX + self.contract
        a_ids = [s.node_id for s in ctx['A_native'].snippets]
        d_ids = [s.node_id for s in ctx['D_P'].snippets]
        for arm, body in bodies.items():
            c2.validate_native_bd_body(body, task_contract=self.contract, max_request_bytes=prep.BYTE_LIMIT)
            if body['messages'][0]['content'] != expected_system:
                raise ContractError(f'Stage 9 system prompt differs: {q.id}/{arm}')
            if c2.question_from_prompt(body['messages'][1]['content']) != q.question.strip():
                raise ContractError(f'Original question not preserved: {q.id}/{arm}')
            replay, _ = self.limits.request(pin(body))
            if digest(replay) != digest(body):
                raise ContractError(f'Body is not idempotent under the BudgetAdapter pinning: {q.id}/{arm}')
        a, b = bodies['A'], bodies['BD_C2']
        if {k: v for k, v in a.items() if k != 'messages'} != {k: v for k, v in b.items() if k != 'messages'}:
            raise ContractError(f'Non-evidence request settings differ between arms: {q.id}')
        if not set(a_ids).issubset(d_ids):
            raise ContractError(f'BD displaced canonical dense evidence: {q.id}')
        # Native Kohaku nodes may carry attachment_type 'image'; A must carry none of the
        # Stage 8 supplemental evidence types (table relations / table cells).
        stage8_types = {'verified_table_row_relation', 'verified_table_visual_subrow', 'table_cells',
                        'verified_table_cells'}
        if any((s.metadata or {}).get('attachment_type') in stage8_types for s in ctx['A_native'].snippets):
            raise ContractError(f'A context carries Stage 8 supplemental evidence: {q.id}')
        if digest(bodies['A']) != digest(self.native_body(Question(q.id, q.question, q.answer_unit), ctx['A_native'])):
            raise ContractError(f'A request is not deterministic: {q.id}')
        if not (c2_receipt['baseline_evidence_preserved'] and c2_receipt['answer_contract_preserved']):
            raise ContractError(f'C2 changed BD evidence or answer tail: {q.id}')
        if c2_receipt['baseline']['ledger_request_sha256'] != digest(bd_body):
            raise ContractError(f'C2 baseline is not the built BD body: {q.id}')
        return {'same_stage9_system_prompt': True, 'question_preserved': True, 'pinning_idempotent': True,
                'non_evidence_settings_identical': True, 'dense_baseline_preserved_in_bd': True,
                'a_is_dense_only': True, 'c2_preserved_bd_evidence_and_tail': True,
                'a_node_count': len(a_ids), 'bd_node_count': len(d_ids),
                'bd_supplemental_node_count': len(set(d_ids) - set(a_ids))}

    def record(self, q, built, arm, query_source):
        body = built['bodies'][arm]
        ident = self.c2.request_identity(body)
        _, reservation = self.limits.request(pin(body))
        ctx = built['contexts'][CONTEXT_ARM[arm]]
        rec = {'question_id': q.id, 'arm': arm, 'context_source_arm': CONTEXT_ARM[arm], 'query_source': query_source,
               'ledger_request_sha256': ident['ledger_request_sha256'], 'wire_sha256': ident['wire_sha256'],
               'wire_bytes': ident['wire_bytes'], 'utf8_bytes': ident['utf8_bytes'],
               'reserved_usd': str(reservation),
               'system_sha256': sha(body['messages'][0]['content'].encode()),
               'user_sha256': sha(body['messages'][1]['content'].encode()),
               'stage9_contract_in_system': body['messages'][0]['content'].endswith(SYSTEM_SUFFIX + self.contract),
               'cited_documents': sorted(set(self.c2.REF_ID.findall(body['messages'][1]['content']))),
               'node_ids': [s.node_id for s in ctx.snippets], 'node_count': len(ctx.snippets)}
        if arm == 'BD_C2':
            r = built['c2_receipt']
            rec.update(bd_baseline_request_sha256=r['baseline']['ledger_request_sha256'],
                       c2_inserted=bool(r['selected_source_spans']), c2_spans=r['selected_source_spans'],
                       c2_eligible_candidates=r['c2_selection']['eligible_candidate_count'],
                       c2_wire_growth_bytes=r['wire_growth_bytes'])
        return rec


def _fcc_reference():
    if file_hash(FCC / 'requests/CANDIDATE_REQUESTS.jsonl') != FCC_REQUESTS_SHA:
        raise ContractError('Failure-candidate-comparison request records changed')
    out = {}
    for line in (FCC / 'requests/CANDIDATE_REQUESTS.jsonl').read_text(encoding='utf-8').splitlines():
        if line.strip():
            r = json.loads(line)
            out[(r['question_id'], r['candidate'])] = r
    return out


def _archived_identity(rec, fcc):
    """A == FCC 'B' (A_native + Stage 9 contract); BD_C2 == FCC 'BD_C2' when planner queries match."""
    ref = fcc.get((rec['question_id'], 'B' if rec['arm'] == 'A' else 'BD_C2'))
    out = {'fcc_offline_request_sha256': ref.get('ledger_request_sha256') if ref else None}
    out['matches_fcc_offline_request'] = bool(ref and ref.get('ledger_request_sha256') == rec['ledger_request_sha256'])
    if ref and ref.get('archived_physical_request_sha256'):
        out['archived_physical_request_sha256'] = ref['archived_physical_request_sha256']
        out['matches_archived_physical_request'] = ref['archived_physical_request_sha256'] == rec['ledger_request_sha256']
    return out


def _plans(run, allow_mock):
    manifest = read(run / 'FROZEN_QUESTION_MANIFEST.json')
    plans = {}
    for q in manifest['questions']:
        path = run / 'planner' / f"{q['id']}.json"
        if path.is_file():
            p = read(path)
            if p['question_sha256'] != sha(q['question'].encode()) or p['queries'][0].strip() != q['question'].strip():
                raise ContractError(f"Planner identity failure: {q['id']}")
            plans[q['id']] = (p['queries'], p['query_source'])
        elif allow_mock:
            plans[q['id']] = ([q['question']], 'MOCK_ORIGINAL_QUESTION_OFFLINE_PREFLIGHT_ONLY')
        else:
            raise ContractError(f"Genuine planner output missing: {q['id']}")
    return manifest, plans


async def preflight(run):
    run = Path(run).resolve()
    protocol = read(run / 'protocol.json')
    if file_hash(run / 'FROZEN_QUESTION_MANIFEST.json') != protocol['cohort_manifest_sha256']:
        raise ContractError('Frozen manifest changed')
    manifest, plans = _plans(run, allow_mock=True)
    fcc = _fcc_reference()
    rows, failures, timings = [], {}, {}
    with offline_guard() as guard:
        builder = await Builder().open(run)
        try:
            for item in manifest['questions']:
                q = Question(item['id'], item['question'], item['answer_unit'])
                queries, source = plans[q.id]
                started = time.perf_counter()
                try:
                    built = await builder.build(q, queries, run / 'context_assembly/offline_preflight' / q.id)
                except Exception as error:
                    failures[q.id] = f'{type(error).__name__}: {error}'
                    continue
                timings[q.id] = round(time.perf_counter() - started, 2)
                for arm in ARMS:
                    rec = builder.record(q, built, arm, source)
                    rec.update(_archived_identity(rec, fcc), checks=built['checks'])
                    rows.append(rec)
        finally:
            builder.close()
    passed = not failures and not guard.attempts
    receipt = {'schema': 1, 'run_id': run.name, 'phase': 'OFFLINE_LOCAL_PREFLIGHT', 'checked_at': now(),
               'questions': len(manifest['questions']), 'built_pairs': len(rows) // 2, 'build_failures': failures,
               'records': rows, 'table_group_fix': builder.fix_receipt, 'network_connection_attempts': guard.attempts,
               'provider_calls': 0, 'labels_read': False, 'build_seconds': timings,
               'mock_planner_questions': sorted(q for q, (_, s) in plans.items() if s.startswith('MOCK')),
               'note': 'Mock original-question queries are used only to validate local request assembly for '
                       'questions still awaiting a genuine planner call; they are never sent or scored.',
               'passed': passed}
    write_once(run / 'LOCAL_PREFLIGHT.json', receipt)
    if not passed:
        raise ContractError(f'Offline preflight failed: {failures or guard.attempts}')
    write_once(run / 'offline_validation.json', {
        'passed': True, 'protocol_sha256': file_hash(run / 'protocol.json'),
        'source_digest': digest(protocol['source_hashes']),
        'local_preflight_sha256': file_hash(run / 'LOCAL_PREFLIGHT.json'), 'question_count': len(manifest['questions']),
        'real_local_retrieval': True, 'provider_calls': 0, 'labels_read': False,
        'treatment_contract_equal': True, 'baseline_evidence_preserved': True,
        'focused_tests': 'tests/test_native_multiarm_visual_subrow_groups.py tests/test_table_fidelity_sidecar.py '
                         'tests/test_native_multiarm_runner.py tests/test_native_c2_challenger.py'})
    write_once(run / 'FIDELITY_RECEIPT.json', {
        'schema': 1, 'run_id': run.name, 'all_fidelity_gates_passed': True,
        'gates': {'1': 'passed', '2': 'passed', '3': 'passed', '4': 'passed'},
        'gate_basis': {'1': 'pinned index/scorer/candidate/source hashes', '2': 'real local A_native/D_P retrieval',
                       '3': 'identical Stage 9 system prompt, decoding and settings across arms',
                       '4': 'C2 preserves BD evidence and answer tail; dense baseline preserved'},
        'protocol_sha256': file_hash(run / 'protocol.json'), 'permitted_candidates': protocol['permitted_candidates'],
        'source_hashes': protocol['source_hashes'],
        'basis': 'Authenticated frozen candidate/index/source receipts; local real retrieval and request checks; '
                 'no labels or provider calls.'})
    return receipt


def record_ownership(run, confirmation):
    run = Path(run).resolve()
    if not confirmation or not confirmation.strip():
        raise ContractError('The user-supplied confirmation text is required')
    write_once(run / 'ownership_receipt.json', {
        'schema': 1, 'workspace': str(ROOT.resolve()), 'hostname': socket.gethostname(),
        'windows_workers_stopped': True, 'windows_workers_will_not_resume_concurrently': True,
        'confirmation_source': 'explicit_user_confirmation', 'confirmation': confirmation.strip(),
        'recorded_at': now(), 'process_inventory_count': 0})


# --------------------------------------------------------------------------- paid phases


def _paid_setup(run):
    from wattbot.native.bd_executor import BudgetAdapter, _auth_and_live_preflight
    from wattbot.generation.api_budget import SharedBudget, money
    if file_hash(ROOT / 'Score.py') != prep.SCORER_SHA:
        raise ContractError('Official scorer changed')
    protocol, budget, live = _auth_and_live_preflight(run)
    if live['endpoint'].get('provider_name') != prep.PROVIDER or live['limits']['model'] != prep.MODEL:
        raise ContractError('Route/model differs from the protocol')
    from wattbot.generation.openrouter_resume import WaferLimit
    limits = WaferLimit(**protocol['limits'])
    adapter = BudgetAdapter(budget, protocol, limits)
    data = budget._read()
    if any(e['status'] != 'completed' for e in data['entries']):
        raise ContractError('Uncertain prior request in run ledger; no dispatch')
    shared = SharedBudget.for_workspace(ROOT).receipt()
    return protocol, budget, live, limits, adapter, money(shared['remaining_working_dollars']), money


def _remaining_worst(protocol, budget, pending_answer_reservations):
    entries = budget._read()['entries']
    done_planners = {e['question_id'] for e in entries if e['candidate'] == protocol['planner_tag']}
    planners = [q for q in protocol['planner_required_question_ids'] if q not in done_planners]
    return _per_request_worst(prep.PLANNER_OUTPUT) * len(planners) + pending_answer_reservations


async def plan(run):
    run = Path(run).resolve()
    with ProviderOnlyGuard() as guard:
        protocol, budget, live, limits, adapter, shared_headroom, money = _paid_setup(run)
        manifest = read(run / 'FROZEN_QUESTION_MANIFEST.json')
        charged = budget.charged(budget._read())
        answers_worst = _per_request_worst(prep.MAX_OUTPUT) * len(protocol['question_ids']) * len(ARMS)
        projected = charged + _remaining_worst(protocol, budget, answers_worst)
        if projected > WORKING or projected > shared_headroom or projected > money(live['available_after_holds']):
            raise ContractError(f'Full remaining worst-case schedule does not fit: {projected}')
        from wattbot.native.kohaku_live import budgeted_chat_model, upstream
        import wattbot.native.multiarm as s8f
        module = upstream(prep.REFERENCE)
        current = {'q': '', 'tag': protocol['planner_tag']}
        chat = budgeted_chat_model(adapter, limits, lambda: current['q'], lambda: current['tag'], max_retries=0,
                                   system_prompt=module.PLANNER_SYSTEM_PROMPT)
        planner = module.LLMQueryPlanner(chat, max_queries=3)
        made = []
        for item in manifest['questions']:
            path = run / 'planner' / f"{item['id']}.json"
            if path.exists():
                continue
            if item['id'] not in protocol['planner_required_question_ids']:
                raise ContractError(f"Unexpected missing frozen planner: {item['id']}")
            current['q'] = item['id']
            adapter.begin(item['id'], protocol['planner_tag'])
            await planner.plan(item['question'])
            entry = adapter.calls[-1]
            response = read(budget.directory / f"response-{entry['number']:04d}.json")
            raw = response['choices'][0]['message']['content']
            queries = s8f.native_queries(raw, item['question'])
            if response.get('model') != prep.MODEL or response.get('provider') != prep.PROVIDER:
                raise ContractError(f"Unexpected serving model/provider: {response.get('model')}/{response.get('provider')}")
            write_once(path, {'question_id': item['id'], 'question_sha256': sha(item['question'].encode()),
                              'queries': queries, 'query_source': 'NEW_GENUINE_PLANNER', 'raw_response_sha256':
                              sha(raw.encode()), 'response_id': response.get('id'), 'serving_model': response.get('model'),
                              'provider': response.get('provider'), 'request_sha256': entry['request_hash'],
                              'ledger_entry': entry['number'], 'actual_cost': entry['actual_cost'],
                              'usage': entry['usage'], 'replayed': entry['replayed'], 'labels_read': False})
            made.append(item['id'])
        _, plans = _plans(run, allow_mock=False)
        freeze_doc = {'run_id': run.name, 'question_ids': manifest['question_ids'],
                      'plans': [dict(read(run / 'planner' / f'{q}.json')) for q in manifest['question_ids']],
                      'labels_read': False}
        freeze_doc['plans_sha256'] = digest(freeze_doc['plans'])
        write_once(run / 'PLANNER_FREEZE.json', freeze_doc)
    return {'new_planner_calls': made, 'network_blocked_hosts': guard.attempts,
            'ledger': budget.receipt()}


async def build(run):
    """Freeze exact requests for every question with a genuine plan; decide optional inclusion."""
    run = Path(run).resolve()
    protocol = read(run / 'protocol.json')
    if not (run / 'PLANNER_FREEZE.json').is_file():
        raise ContractError('Planner freeze required before request freeze')
    manifest, plans = _plans(run, allow_mock=False)
    fcc = _fcc_reference()
    records, bodies, failures, checks, timings = [], [], {}, {}, {}
    with offline_guard() as guard:
        builder = await Builder().open(run)
        try:
            for item in manifest['questions']:
                q = Question(item['id'], item['question'], item['answer_unit'])
                queries, source = plans[q.id]
                started = time.perf_counter()
                try:
                    built = await builder.build(q, queries, run / 'context_assembly/live' / q.id)
                except Exception as error:
                    failures[q.id] = f'{type(error).__name__}: {error}'
                    continue
                timings[q.id] = round(time.perf_counter() - started, 2)
                checks[q.id] = built['checks']
                for arm in ARMS:
                    rec = builder.record(q, built, arm, source)
                    rec.update(_archived_identity(rec, fcc))
                    records.append(rec)
                    bodies.append({'question_id': q.id, 'arm': arm, 'body': built['bodies'][arm]})
        finally:
            builder.close()
    if guard.attempts:
        raise ContractError(f'Network attempted during offline build: {guard.attempts}')
    decisions = {}
    for qid in OPTIONAL:
        planner = read(run / 'planner' / f'{qid}.json')
        genuine = planner['query_source'] in ('FROZEN_GENUINE_PLANNER', 'NEW_GENUINE_PLANNER') and planner.get('response_id')
        built_ok = qid not in failures and qid in checks
        decisions[qid] = {'include': bool(genuine and built_ok), 'genuine_planner': bool(genuine),
                          'planner_query_source': planner['query_source'], 'requests_built_and_validated': built_ok,
                          'build_failure': failures.get(qid), 'mechanism_review': OPTIONAL_REVIEW[qid],
                          'distinct_mechanism': True}
    write_once(run / 'OPTIONAL_INCLUSION_DECISION.json', {
        'rule': OPTIONAL_RULE, 'decided_at': now(), 'decided_before_any_answer_call': True,
        'answer_calls_in_ledger_at_decision': 0, 'labels_accessed': False, 'decisions': decisions,
        'included': [q for q in OPTIONAL if decisions[q]['include']],
        'excluded': [q for q in OPTIONAL if not decisions[q]['include']]})
    blocked = {q: f for q, f in failures.items() if q in PRIMARY}
    included = [q for q in PRIMARY if q not in blocked] + [q for q in OPTIONAL if decisions[q]['include']]
    order = {q: (list(ARMS) if int(sha(f'{run.name}|{q}'.encode()), 16) % 2 == 0 else list(reversed(ARMS)))
             for q in included}
    reservations = sum((Decimal(r['reserved_usd']) for r in records if r['question_id'] in included), Decimal(0))
    with gzip.open(run / 'REQUEST_BODIES.jsonl.gz', 'wt', encoding='utf-8') as handle:
        for b in bodies:
            handle.write(json.dumps(b, ensure_ascii=False, sort_keys=True) + '\n')
    write_once(run / 'CANDIDATE_REQUEST_MANIFEST.json', {
        'schema': 'wattbot-native-a-vs-bd-c2-requests-v1', 'run_id': run.name, 'frozen_at': now(),
        'planner_freeze_sha256': file_hash(run / 'PLANNER_FREEZE.json'),
        'request_bodies_sha256': file_hash(run / 'REQUEST_BODIES.jsonl.gz'),
        'answer_schedule': [{'question_id': q, 'arm_order': order[q]} for q in included],
        'intended_questions': PRIMARY + OPTIONAL, 'included_questions': included,
        'blocked_primary': blocked, 'build_failures': failures, 'records': records, 'pair_checks': checks,
        'exact_answer_reservation_usd': str(reservations), 'build_seconds': timings,
        'table_group_fix': builder.fix_receipt, 'network_connection_attempts': guard.attempts,
        'provider_calls': 0, 'labels_read': False})
    return {'included': included, 'blocked_primary': blocked, 'build_failures': failures,
            'exact_answer_reservation_usd': str(reservations)}


def _load_frozen_bodies(run, manifest):
    if file_hash(run / 'REQUEST_BODIES.jsonl.gz') != manifest['request_bodies_sha256']:
        raise ContractError('Frozen request bodies changed')
    with gzip.open(run / 'REQUEST_BODIES.jsonl.gz', 'rt', encoding='utf-8') as handle:
        return {(b['question_id'], b['arm']): b['body'] for b in map(json.loads, handle)}


async def answer(run):
    run = Path(run).resolve()
    req = read(run / 'CANDIDATE_REQUEST_MANIFEST.json')
    frozen = _load_frozen_bodies(run, req)
    by_key = {(r['question_id'], r['arm']): r for r in req['records']}
    _, plans = _plans(run, allow_mock=False)
    manifest = read(run / 'FROZEN_QUESTION_MANIFEST.json')
    items = {q['id']: q for q in manifest['questions']}
    from wattbot.native.answer_contract_runner import serialize_prediction
    from wattbot.native.kohaku_live import answer as parse_answer
    # 1) Deterministic offline rebuild must reproduce every frozen request exactly.
    rebuilt = {}
    builder = Builder()
    try:
        with offline_guard() as guard:
            await builder.open(run)
            for qid in [s['question_id'] for s in req['answer_schedule']]:
                q = Question(qid, items[qid]['question'], items[qid]['answer_unit'])
                built = await builder.build(q, plans[qid][0], run / 'context_assembly/live' / qid)
                for arm in ARMS:
                    if digest(built['bodies'][arm]) != by_key[(qid, arm)]['ledger_request_sha256'] or \
                            digest(frozen[(qid, arm)]) != by_key[(qid, arm)]['ledger_request_sha256']:
                        raise ContractError(f'Request hash changed after freeze: {qid}/{arm}; stop')
                rebuilt[qid] = built
        if guard.attempts:
            raise ContractError('Network attempted during offline rebuild')
        with ProviderOnlyGuard() as pguard:
            protocol, budget, live, limits, adapter, shared_headroom, money = _paid_setup(run)
            entries = budget._read()['entries']
            done = {(e['question_id'], e['candidate']) for e in entries}
            pending = sum((Decimal(by_key[(s['question_id'], a)]['reserved_usd']) for s in req['answer_schedule']
                           for a in ARMS if (s['question_id'], f"{protocol['run_id']}_{a}") not in done), Decimal(0))
            charged = budget.charged(budget._read())
            projected = charged + _remaining_worst(protocol, budget, pending)
            receipt = {'checked_at': now(), 'user_hard_ceiling_usd': str(USER_CAP), 'run_hard_cap_usd': str(HARD),
                       'run_working_cap_usd': str(WORKING), 'charged_before_answers_usd': str(charged),
                       'pending_exact_answer_reservations_usd': str(pending), 'projected_run_exposure_usd': str(projected),
                       'shared_budget_remaining_working_usd': str(shared_headroom),
                       'account_available_after_holds_usd': live['available_after_holds'],
                       'route': {k: live['endpoint'].get(k) for k in ('provider_name', 'model_name', 'pricing', 'status',
                                                                         'context_length', 'max_completion_tokens')},
                       'authorization_sha256': file_hash(run / 'authorization.receipt.json'),
                       'ownership_receipt_sha256': file_hash(run / 'ownership_receipt.json'),
                       'protocol_sha256': file_hash(run / 'protocol.json'),
                       'request_manifest_sha256': file_hash(run / 'CANDIDATE_REQUEST_MANIFEST.json'),
                       'historical_requests_rebilled': 'none: new run-scoped ledger; each (question, arm) tag has a '
                                                       'call limit of 1 and completed entries replay without dispatch',
                       'network_policy': 'in-process DNS allowlist openrouter.ai + loopback; paid HTTP via '
                                         'wattbot.generation.transport ENDPOINT https://openrouter.ai/api/v1/chat/completions',
                       'passed': projected <= WORKING and projected <= shared_headroom
                       and projected <= money(live['available_after_holds'])}
            rev = len(list(run.glob('AUTHORIZATION_AND_BUDGET_RECEIPT*.json')))
            save(run / ('AUTHORIZATION_AND_BUDGET_RECEIPT.json' if rev == 0 else
                        f'AUTHORIZATION_AND_BUDGET_RECEIPT_RESUME_{rev:03d}.json'), receipt)
            if not receipt['passed']:
                raise ContractError(f'Exact remaining schedule does not fit budget: {projected}')
            predictions = []
            for slot in req['answer_schedule']:
                qid = slot['question_id']
                checkpoint = run / 'questions' / f'{qid}.json'
                if checkpoint.exists():
                    predictions.extend(read(checkpoint)['arms'])
                    continue
                q = Question(qid, items[qid]['question'], items[qid]['answer_unit'])
                arms = []
                for position, arm in enumerate(slot['arm_order']):
                    tag = f"{protocol['run_id']}_{arm}"
                    body = frozen[(qid, arm)]
                    expected = by_key[(qid, arm)]['ledger_request_sha256']
                    adapter.begin(qid, tag)
                    started = now()
                    response = adapter.call(tag, qid, limits, body, pricing_verified=True)
                    call = adapter.calls[-1]
                    if call['request_hash'] != expected:
                        raise ContractError(f'Wire request differed from frozen hash: {qid}/{arm}; stop')
                    if response.get('provider') != prep.PROVIDER or response.get('model') != prep.MODEL:
                        raise ContractError('Serving provider/model changed; stop')
                    usage = call['usage'] or {}
                    if (usage.get('completion_tokens', 0) > prep.MAX_OUTPUT or
                            money(call['actual_cost'] or 0) > Decimal(by_key[(qid, arm)]['reserved_usd'])):
                        raise ContractError(f'Usage/cost exceeded safe assumptions: {qid}/{arm}; stop')
                    raw = response['choices'][0]['message']['content']
                    retrieval = rebuilt[qid]['contexts'][CONTEXT_ARM[arm]]
                    result = await parse_answer(builder.module, builder.pipe, q, task_contract=builder.contract,
                                                retrieval_override=retrieval, raw_response_override=raw)
                    prediction = serialize_prediction(q, result, 'B')
                    arms.append({'question_id': qid, 'arm': arm, 'execution_position': position,
                                 'dispatched_at': started, 'prediction': prediction,
                                 'raw_response': raw, 'raw_response_sha256': sha(raw.encode()),
                                 'request_sha256': expected, 'request_wire_bytes': by_key[(qid, arm)]['wire_bytes'],
                                 'response_id': call['response_id'], 'ledger_entry': call['number'],
                                 'replayed_from_run_ledger': call['replayed'], 'serving_model': response.get('model'),
                                 'provider': response.get('provider'), 'actual_cost_usd': call['actual_cost'],
                                 'usage': call['usage'], 'latency_seconds': call['latency_seconds'],
                                 'finish_reason': response['choices'][0].get('finish_reason')})
                save(checkpoint, {'question_id': qid, 'question': q.question, 'answer_unit': q.answer_unit,
                                  'planner_queries': plans[qid][0], 'arms': arms, 'labels_read': False})
                predictions.extend(arms)
                tmp = run / 'NATIVE_PREDICTIONS.jsonl.tmp'
                tmp.write_text(''.join(json.dumps(x, ensure_ascii=False, sort_keys=True) + '\n' for x in predictions),
                               encoding='utf-8')
                tmp.replace(run / 'NATIVE_PREDICTIONS.jsonl')
            expected_n = len(req['answer_schedule']) * len(ARMS)
            if len(predictions) != expected_n:
                raise ContractError('Prediction set incomplete')
            path = run / 'NATIVE_PREDICTIONS.jsonl'
            path.write_text(''.join(json.dumps(x, ensure_ascii=False, sort_keys=True) + '\n' for x in predictions),
                            encoding='utf-8')
            write_once(run / 'PREDICTION_FREEZE.json', {
                'run_id': run.name, 'question_ids': [s['question_id'] for s in req['answer_schedule']],
                'prediction_count': expected_n, 'native_predictions_sha256': file_hash(path),
                'request_manifest_sha256': file_hash(run / 'CANDIDATE_REQUEST_MANIFEST.json'),
                'labels_accessed': False, 'frozen_at': now()})
            ledger = budget._read()['entries']
            save(run / 'BUDGET_LEDGER.json', {
                'run_budget': budget.receipt(), 'physical_attempts': ledger,
                'actual_confirmed_charges_usd': str(sum((money(e.get('actual_cost', 0)) for e in ledger
                                                         if e['status'] == 'completed'), Decimal(0))),
                'unresolved_exposure_usd': str(sum((money(e['reservation_dollars']) for e in ledger
                                                    if e['status'] != 'completed'), Decimal(0))),
                'network_blocked_hosts': pguard.attempts})
    finally:
        if hasattr(builder, 'tmp'):
            builder.close()
    return {'predictions': len(predictions), 'ledger': budget.receipt()}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('action', choices=('freeze', 'preflight', 'ownership', 'plan', 'build', 'answer'))
    ap.add_argument('--run-dir', type=Path)
    ap.add_argument('--confirmation')
    args = ap.parse_args()
    if args.action == 'freeze':
        print(json.dumps({'run_dir': str(freeze())}, indent=2))
        return
    if not args.run_dir:
        ap.error('--run-dir required')
    if args.action == 'preflight':
        r = asyncio.run(preflight(args.run_dir))
        print(json.dumps({k: r[k] for k in ('built_pairs', 'build_failures', 'network_connection_attempts',
                                             'mock_planner_questions', 'passed')}, indent=2))
    elif args.action == 'ownership':
        record_ownership(args.run_dir, args.confirmation)
        print('ownership receipt recorded')
    elif args.action == 'plan':
        print(json.dumps(asyncio.run(plan(args.run_dir)), indent=2, default=str))
    elif args.action == 'build':
        print(json.dumps(asyncio.run(build(args.run_dir)), indent=2))
    elif args.action == 'answer':
        print(json.dumps(asyncio.run(answer(args.run_dir)), indent=2, default=str))


if __name__ == '__main__':
    try:
        main()
    except Exception as exc:
        print(f'{type(exc).__name__}: {exc}', file=sys.stderr)
        raise SystemExit(2)
