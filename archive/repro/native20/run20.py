"""Stage 13 native evaluation: BD_C2 vs BD_C2_V vs BD_C2_F_V on the frozen 20-question manifest (paid, opt-in).

Built on the pinned A-vs-BD_C2 harness (src/wattbot/native/bd_c2_builder.py): same Builder, Stage 9 answer contract,
model/route/decoding pinning, citation normalisation and serializer, Stage 9 BudgetAdapter + RunBudget ledger,
provider-only network guard and official scorer. Only the evidence context differs between configurations:
  BD_C2      Builder BD_C2 body (D_P + C2)
  BD_C2_V    figure_ties.apply(BD_C2)                               (Stage 12)
  BD_C2_F_V  figure_ties.apply(BD_C2 built with the F1 fusion sidecar) (Stage 13; fusion swapped in per build)
Policies (pre-declared in protocol.json):
  * one genuine planner result per question, shared by all configurations;
  * identical serialized requests across configurations are dispatched once and the response is shared
    (disclosed: this prevents measuring inference stochasticity between configurations);
  * diagnostic requests byte-identical to requests answered in run a_vs_bd_c2_2aeaacdc_916e0bcb, under an identical
    model route / limits / generation, reuse that response (re-parsed and checked against the stored prediction);
  * sequential dispatch: before each call, charged + this request's reservation must fit the $0.15 working cap
    (hard $0.20 incl. the RunBudget $0.05 reserve); otherwise stop and freeze what exists.

Phases: freeze | preflight | ownership | plan | build | answer | score
"""
from __future__ import annotations

import argparse
import asyncio
import gzip
import hashlib
import json
from decimal import Decimal
from pathlib import Path
import sqlite3
import sys
import time

ROOT = Path(__file__).resolve().parents[3]
for extra in (ROOT, ROOT / 'repro/stage8d', ROOT / 'repro/stage8f'):
    sys.path.insert(0, str(extra))

from wattbot.native import bd_c2_builder as ev  # noqa: E402
from wattbot.native.bd_c2_builder import ContractError, Question, digest, file_hash, now, offline_guard, pin, prep, read, save, sha, write_once
from wattbot.visual import figure_ties  # noqa: E402
from wattbot.retrieval import lexical_ranking as lr  # noqa: E402
from wattbot.retrieval import lexical_depth as ra  # noqa: E402
from wattbot.corpus.extraction_cache import ExtractionCache  # noqa: E402
from wattbot.retrieval.lexical_e2e import make_fusion_search  # noqa: E402

OUT_BASE = ROOT / 'outputs/research/native20_eval'
S13 = ROOT / 'outputs/research/stage13_table_raster_research/stage13_20261124'
MANIFEST = S13 / 'NATIVE20_EVALUATION_MANIFEST.json'
PREV = ROOT / 'outputs/research/native_a_vs_bd_c2_failure_eval/a_vs_bd_c2_2aeaacdc_916e0bcb'
CONFIGS = ('BD_C2', 'BD_C2_V', 'BD_C2_F_V')
HARD, RESERVE = Decimal('0.20'), Decimal('0.05')
WORKING = HARD - RESERVE
PLANNER_RESERVATION_BOUND = Decimal('0.002')  # >3x the observed planner reservation ($0.000613)
USER_AUTHORIZATION = ('I authorize the prepared 20-question native evaluation, with a hard total budget of $0.20 '
                      'for this experiment.')
EXTRA_SOURCES = ('archive/repro/native20/run20.py', 'src/wattbot/visual/figure_ties.py', 'src/wattbot/retrieval/lexical_e2e.py',
                 'src/wattbot/retrieval/lexical_ranking.py', 'src/wattbot/retrieval/lexical_depth.py',
                 'src/wattbot/corpus/extraction_cache.py', 'src/wattbot/visual/figure_evidence.py', 'src/wattbot/visual/vector_figures.py',
                 'outputs/research/stage8d_hybrid_evidence/offline_run_20261121_v13/authenticated_kohaku_nodes_fts5.sqlite')


# --------------------------------------------------------------------------- freeze

def _inputs(qids):
    import pandas as pd  # id/question/answer_unit only; no label columns
    f = pd.read_csv(ROOT / 'data/raw/train_QA.csv', dtype=str, usecols=['id', 'question', 'answer_unit']).fillna('')
    rows = {r.id: (r.question, r.answer_unit) for r in f.itertuples(index=False)}
    return {q: rows[q] for q in qids}


def _sources():
    s = ev._source_hashes()
    for rel in EXTRA_SOURCES:
        p = ROOT / rel
        if p.exists():
            s[str(p.resolve())] = file_hash(p)
    return s


def freeze():
    m = read(MANIFEST)
    body = {k: v for k, v in m.items() if k != 'manifest_sha256'}
    if sha(json.dumps(body, indent=1, ensure_ascii=False).encode()) != m['manifest_sha256']:
        raise ContractError('Frozen NATIVE20 manifest changed')
    if list(m['configurations']) != list(CONFIGS):
        raise ContractError('Configuration set differs from the frozen manifest')
    diag = [d['question_id'] for d in m['diagnostic']]
    unt = [u['question_id'] for u in m['untouched']]
    qids = diag + unt
    if len(qids) != 20 or len(set(qids)) != 20:
        raise ContractError('Exactly 20 distinct questions required')
    inputs = _inputs(qids)
    for u in m['untouched']:
        if sha(inputs[u['question_id']][0].encode()) != u['question_sha256']:
            raise ContractError(f"Untouched question text changed: {u['question_id']}")
    questions, copies = [], {}
    for q in qids:
        text, unit = inputs[q]
        entry = {'id': q, 'question': text, 'answer_unit': unit, 'cohort': 'diagnostic' if q in diag else 'untouched'}
        if q in diag:
            src = PREV / 'planner' / f'{q}.json'
            p = read(src)
            if p['question_sha256'] != sha(text.encode()) or not p.get('response_id') or p.get('labels_read'):
                raise ContractError(f'Diagnostic planner identity failure: {q}')
            copies[q] = dict(p, copied_from=str(src.relative_to(ROOT)), copied_from_sha256=file_hash(src))
            entry['planner'] = {'status': 'FROZEN_GENUINE_PLANNER', 'source': str(src.relative_to(ROOT)),
                                'response_id': p['response_id']}
        else:
            entry['planner'] = {'status': 'NEEDS_GENUINE_PLANNER_CALL'}
        questions.append(entry)
    manifest = {'schema': 'wattbot-native20-v1', 'source_manifest': str(MANIFEST.relative_to(ROOT)),
                'source_manifest_sha256': m['manifest_sha256'], 'diagnostic_question_ids': diag,
                'untouched_question_ids': unt, 'question_ids': qids, 'questions': questions,
                'configurations': m['configurations'], 'labels_accessed': False}
    run_id = 'native20_' + sha(json.dumps(manifest, sort_keys=True).encode())[:8] + '_' + file_hash(Path(__file__))[:8]
    run = OUT_BASE / run_id
    if run.exists():
        raise ContractError(f'Run directory exists: {run}')
    run.mkdir(parents=True)
    write_once(run / 'FROZEN_QUESTION_MANIFEST.json', manifest)
    for q, p in copies.items():
        write_once(run / 'planner' / f'{q}.json', p)
    needs = [q for q in unt]
    tags = {c: f'{run_id}_{c}' for c in CONFIGS}
    planner_tag = f'{run_id}_planner'
    limits = {'model': prep.MODEL, 'input_per_million': prep.INPUT_PRICE, 'output_per_million': prep.OUTPUT_PRICE,
              'context_tokens': 1048576, 'max_output_tokens': prep.MAX_OUTPUT, 'max_request_bytes': prep.BYTE_LIMIT,
              'deadline_seconds': 120}
    prev_protocol = read(PREV / 'protocol.json')
    if prev_protocol['limits'] != limits:
        raise ContractError('Limits differ from the previous native run')
    maximum = len(needs) + len(qids) * len(CONFIGS)
    protocol = {
        'schema': 1, 'run_id': run_id,
        'task': 'Stage 13 native evaluation: BD_C2 vs BD_C2_V vs BD_C2_F_V (20 questions, 2 reporting cohorts)',
        'profile': 'semantic_candidate', 'cohort': 'development-manifest:' + run.relative_to(ROOT).as_posix(),
        'cohort_manifest': str((run / 'FROZEN_QUESTION_MANIFEST.json').resolve()),
        'cohort_manifest_sha256': file_hash(run / 'FROZEN_QUESTION_MANIFEST.json'),
        'question_ids': qids, 'diagnostic_question_ids': diag, 'untouched_question_ids': unt,
        'planner_required_question_ids': needs, 'source_hashes': _sources(),
        'candidate_sha256': file_hash(ROOT / 'configs/inference/candidate.json'), 'scorer_sha256': prep.SCORER_SHA,
        'index_sha256': {'native_db': file_hash(prep.INDEX / 'native.db'), 'manifest': file_hash(prep.INDEX / 'manifest.json')},
        'model_route': prev_protocol['model_route'], 'limits': limits, 'native_max_output_tokens': prep.MAX_OUTPUT,
        'native_tag': tags['BD_C2'], 'planner_tag': planner_tag,
        'permitted_candidates': [planner_tag] + [tags[c] for c in CONFIGS],
        'candidate_call_limits': {planner_tag: 1, **{tags[c]: 1 for c in CONFIGS}},
        'forecast': {'maximum_physical_requests': maximum, 'required_working_cap': str(WORKING),
                     'required_total_allocation': str(HARD), 'reserve': str(RESERVE), 'user_hard_ceiling_usd': str(HARD),
                     'no_dedup_worst_case_note': 'The no-dedup worst case exceeds the cap; spend is enforced per request '
                                                 '(reservation against the working cap before every dispatch) and the run '
                                                 'stops before exceeding it.',
                     'expected_usd_from_manifest': m['estimate']['expected_usd']},
        'generation': prev_protocol['generation'],
        'configurations': m['configurations'],
        'policies': {'shared_planner': True, 'dedup_identical_requests_across_configurations': True,
                     'dedup_disclosure': 'response reuse across configurations prevents measuring inference stochasticity',
                     'reuse_prior_run': {'run': str(PREV.relative_to(ROOT)), 'condition': 'byte-identical serialized '
                                         'request and identical model_route/limits/generation'},
                     'extraction_cache': 'verified persistent extraction cache (Stage 13; 61/61 + 122 rebuilds '
                                         'hash-equal to uncached builds); answer-phase rebuild must reproduce frozen hashes',
                     'labels_after_prediction_freeze_only': True},
        'selection_rule': read(S13 / 'NATIVE20_EVALUATION_MANIFEST.json').get('selection_rule') or
                          'Adopt BD_C2_F_V only if, on the 16 untouched questions, it has no official row-score '
                          'regressions against BD_C2_V and at least one row-score gain; otherwise keep BD_C2_V, or '
                          'BD_C2 if BD_C2_V regresses against BD_C2. (NATIVE_EVALUATION_READINESS.md)'}
    write_once(run / 'protocol.json', protocol)
    auth = {'schema': 1, 'authorized': True, 'confirmation_source': 'explicit_user_confirmation',
            'confirmation': 'User message for this experiment: "' + USER_AUTHORIZATION + '" Bounded run allocation: '
                            '$0.20 hard = $0.15 working + $0.05 reserve.',
            'workspace': str(ROOT.resolve()), 'output': str(run.resolve()),
            'protocol_sha256': file_hash(run / 'protocol.json'), 'question_ids': qids, 'limits': limits,
            'provider': prep.PROVIDER, 'permitted_candidates': protocol['permitted_candidates'],
            'candidate_call_limits': protocol['candidate_call_limits'], 'maximum_physical_requests': maximum,
            'working_cap': str(WORKING), 'hard_cap': str(HARD), 'reserve': str(RESERVE),
            'budget_mode': 'bounded_incremental', 'maximum_actual_spend_usd': str(HARD),
            'note': 'Scoped only to this native20 run. No proof calls, no retries, no fallback provider.'}
    write_once(run / 'authorization.json', auth)
    return run


# --------------------------------------------------------------------------- building

class Multi:
    """ev.Builder + experiment-scoped verified extraction cache + per-build lexical sidecar selection."""

    async def open(self, run):
        self.b = await ev.Builder().open(run)
        self.xc = ExtractionCache()
        ra.install(self.b.s8f, [16], self.xc)
        s8d = self.b.s8f.s8d
        self.orig = s8d._stage13_original_search
        db = sqlite3.connect(f'file:{lr.FTS.as_posix()}?mode=ro', uri=True)
        idx = lr.Index(db)
        db.close()
        self.fusion = make_fusion_search(idx, self.orig)
        return self

    def close(self):
        self.b.s8f.s8d._stage13_original_search = self.orig
        self.b.close()

    def check(self, q, body):
        b = self.b
        b.c2.validate_native_bd_body(body, task_contract=b.contract, max_request_bytes=prep.BYTE_LIMIT)
        if body['messages'][0]['content'] != b.base_system + ev.SYSTEM_SUFFIX + b.contract:
            raise ContractError(f'Stage 9 system prompt differs: {q.id}')
        if b.c2.question_from_prompt(body['messages'][1]['content']) != q.question.strip():
            raise ContractError(f'Original question not preserved: {q.id}')
        if digest(b.limits.request(pin(body))[0]) != digest(body):
            raise ContractError(f'Body not idempotent under pinning: {q.id}')

    async def build(self, q, queries, ctx_dir):
        s8d, b = self.b.s8f.s8d, self.b
        out = {}
        s8d._stage13_original_search = self.orig
        base = await b.build(q, queries, ctx_dir / 'bm25')
        s8d._stage13_original_search = self.fusion
        try:
            fus = await b.build(q, queries, ctx_dir / 'fusion')
        finally:
            s8d._stage13_original_search = self.orig
        if digest(base['bodies']['A']) != digest(fus['bodies']['A']):
            raise ContractError(f'Dense baseline differs between lexical configurations: {q.id}')
        for name, built, vt in (('BD_C2', base, False), ('BD_C2_V', base, True), ('BD_C2_F_V', fus, True)):
            body = built['bodies']['BD_C2']
            vrec = None
            if vt:
                node_ids = [s.node_id for s in built['contexts']['D_P'].snippets]
                body, vrec = figure_ties.apply(body, q.question, q.answer_unit, node_ids, root=ROOT, parsed=b.parsed,
                                               sources=b.sources, task_contract=b.contract)
            self.check(q, body)
            out[name] = {'body': body, 'context': built['contexts']['D_P'], 'c2_receipt': built['c2_receipt'],
                         'v_receipt': vrec, 'lexical': 'fusion_F1' if built is fus else 'fts5_bm25'}
        settings = [{k: v for k, v in out[c]['body'].items() if k != 'messages'} for c in CONFIGS]
        if any(s != settings[0] for s in settings):
            raise ContractError(f'Non-evidence settings differ across configurations: {q.id}')
        return out

    def record(self, q, cfg, item, query_source):
        body = item['body']
        ident = self.b.c2.request_identity(body)
        _, reservation = self.b.limits.request(pin(body))
        r = item['c2_receipt']
        return {'question_id': q.id, 'config': cfg, 'lexical': item['lexical'], 'query_source': query_source,
                'ledger_request_sha256': ident['ledger_request_sha256'], 'wire_bytes': ident['wire_bytes'],
                'utf8_bytes': ident['utf8_bytes'], 'reserved_usd': str(reservation),
                'node_ids': [s.node_id for s in item['context'].snippets],
                'cited_documents': sorted(set(self.b.c2.REF_ID.findall(body['messages'][1]['content']))),
                'c2_inserted': bool(r['selected_source_spans']), 'c2_spans': r['selected_source_spans'],
                'v_policy': (item['v_receipt'] or {}).get('policy')}


def _prev_reuse():
    """(qid -> {request_sha256: prior arm record}) for answered BD_C2 requests of the previous native run."""
    proto, mine = read(PREV / 'protocol.json'), None
    out = {}
    for qf in (PREV / 'questions').glob('*.json'):
        d = read(qf)
        for a in d['arms']:
            out.setdefault(d['question_id'], {})[a['request_sha256']] = dict(a, _checkpoint=str(qf.relative_to(ROOT)),
                                                                             _checkpoint_sha256=file_hash(qf))
    return proto, out


async def preflight(run):
    run = Path(run).resolve()
    protocol = read(run / 'protocol.json')
    manifest, plans = ev._plans(run, allow_mock=True)
    rows, failures = [], {}
    with offline_guard() as guard:
        mb = await Multi().open(run)
        try:
            for item in manifest['questions']:
                q = Question(item['id'], item['question'], item['answer_unit'])
                queries, source = plans[q.id]
                try:
                    built = await mb.build(q, queries, run / 'context_assembly/offline_preflight' / q.id)
                except Exception as error:
                    failures[q.id] = f'{type(error).__name__}: {error}'
                    continue
                for c in CONFIGS:
                    rows.append(mb.record(q, c, built[c], source))
        finally:
            mb.close()
    passed = not failures and not guard.attempts
    write_once(run / 'LOCAL_PREFLIGHT.json', {
        'schema': 1, 'run_id': run.name, 'checked_at': now(), 'records': rows, 'build_failures': failures,
        'network_connection_attempts': guard.attempts, 'provider_calls': 0, 'labels_read': False,
        'extraction_cache_stats': mb.xc.stats,
        'mock_planner_questions': sorted(q for q, (_, s) in plans.items() if s.startswith('MOCK')), 'passed': passed})
    if not passed:
        raise ContractError(f'Offline preflight failed: {failures or guard.attempts}')
    write_once(run / 'offline_validation.json', {
        'passed': True, 'protocol_sha256': file_hash(run / 'protocol.json'),
        'source_digest': digest(protocol['source_hashes']), 'local_preflight_sha256': file_hash(run / 'LOCAL_PREFLIGHT.json'),
        'question_count': len(manifest['questions']), 'real_local_retrieval': True, 'provider_calls': 0,
        'labels_read': False, 'treatment_contract_equal': True, 'baseline_evidence_preserved': True,
        'focused_tests': 'tests/test_stage13_mechanisms.py tests/test_stage13_extraction_cache.py '
                         'tests/test_stage12_mechanisms.py tests/test_native20_run.py'})
    write_once(run / 'FIDELITY_RECEIPT.json', {
        'schema': 1, 'run_id': run.name, 'all_fidelity_gates_passed': True,
        'gates': {'1': 'passed', '2': 'passed', '3': 'passed', '4': 'passed'},
        'gate_basis': {'1': 'pinned index/scorer/candidate/source hashes', '2': 'real local retrieval for all configs',
                       '3': 'identical Stage 9 system prompt, decoding and settings across configurations',
                       '4': 'C2 and figure ties preserve BD evidence and answer tail; dense baseline identical'},
        'protocol_sha256': file_hash(run / 'protocol.json'), 'permitted_candidates': protocol['permitted_candidates'],
        'source_hashes': protocol['source_hashes'], 'basis': 'offline; no labels or provider calls'})
    return {'records': len(rows), 'failures': failures, 'mock': sorted(q for q, (_, s) in plans.items() if s.startswith('MOCK'))}


# --------------------------------------------------------------------------- paid: planner

async def plan(run):
    run = Path(run).resolve()
    with ev.ProviderOnlyGuard() as guard:
        protocol, budget, live, limits, adapter, shared_headroom, money = ev._paid_setup(run)
        manifest = read(run / 'FROZEN_QUESTION_MANIFEST.json')
        charged = budget.charged(budget._read())
        pending = [q['id'] for q in manifest['questions'] if not (run / 'planner' / f"{q['id']}.json").exists()]
        if charged + PLANNER_RESERVATION_BOUND * len(pending) > WORKING:
            raise ContractError('Planner phase does not fit the working cap')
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
                raise ContractError(f"Unexpected missing planner: {item['id']}")
            current['q'] = item['id']
            adapter.begin(item['id'], protocol['planner_tag'])
            await planner.plan(item['question'])
            entry = adapter.calls[-1]
            response = read(budget.directory / f"response-{entry['number']:04d}.json")
            raw = response['choices'][0]['message']['content']
            if response.get('model') != prep.MODEL or response.get('provider') != prep.PROVIDER:
                raise ContractError('Unexpected serving model/provider')
            queries = s8f.native_queries(raw, item['question'])
            write_once(path, {'question_id': item['id'], 'question_sha256': sha(item['question'].encode()),
                              'queries': queries, 'query_source': 'NEW_GENUINE_PLANNER',
                              'raw_response_sha256': sha(raw.encode()), 'response_id': response.get('id'),
                              'serving_model': response.get('model'), 'provider': response.get('provider'),
                              'request_sha256': entry['request_hash'], 'ledger_entry': entry['number'],
                              'actual_cost': entry['actual_cost'], 'usage': entry['usage'], 'latency_seconds':
                              entry['latency_seconds'], 'replayed': entry['replayed'], 'labels_read': False})
            made.append(item['id'])
        ev._plans(run, allow_mock=False)
        doc = {'run_id': run.name, 'question_ids': manifest['question_ids'],
               'plans': [read(run / 'planner' / f'{q}.json') for q in manifest['question_ids']], 'labels_read': False}
        doc['plans_sha256'] = digest(doc['plans'])
        write_once(run / 'PLANNER_FREEZE.json', doc)
    return {'new_planner_calls': made, 'blocked_hosts': guard.attempts, 'ledger': budget.receipt()}


# --------------------------------------------------------------------------- offline: request freeze

async def build(run):
    run = Path(run).resolve()
    protocol = read(run / 'protocol.json')
    if not (run / 'PLANNER_FREEZE.json').is_file():
        raise ContractError('Planner freeze required')
    manifest, plans = ev._plans(run, allow_mock=False)
    prev_protocol, prev = _prev_reuse()
    same_cfg = all(prev_protocol[k] == protocol[k] for k in ('model_route', 'limits', 'generation'))
    records, bodies, failures = [], [], {}
    with offline_guard() as guard:
        mb = await Multi().open(run)
        try:
            for item in manifest['questions']:
                q = Question(item['id'], item['question'], item['answer_unit'])
                queries, source = plans[q.id]
                try:
                    built = await mb.build(q, queries, run / 'context_assembly/live' / q.id)
                except Exception as error:
                    failures[q.id] = f'{type(error).__name__}: {error}'
                    continue
                for c in CONFIGS:
                    records.append(mb.record(q, c, built[c], source))
                    bodies.append({'question_id': q.id, 'config': c, 'body': built[c]['body']})
        finally:
            mb.close()
    if guard.attempts or failures:
        raise ContractError(f'Offline build failed: {failures or guard.attempts}')
    # dispatch units: one per distinct (question, request hash)
    units, by_q = [], {}
    for r in records:
        by_q.setdefault(r['question_id'], []).append(r)
    for qid in manifest['question_ids']:
        order = list(CONFIGS) if int(sha(f'{run.name}|{qid}'.encode()), 16) % 2 == 0 else list(reversed(CONFIGS))
        seen = {}
        for c in order:
            r = next(x for x in by_q[qid] if x['config'] == c)
            h = r['ledger_request_sha256']
            if h in seen:
                seen[h]['configs'].append(c)
                continue
            prior = prev.get(qid, {}).get(h) if same_cfg else None
            u = {'question_id': qid, 'request_sha256': h, 'configs': [c], 'dispatch_tag_config': c,
                 'reserved_usd': r['reserved_usd'], 'source': 'REUSE_PRIOR_RUN' if prior else 'DISPATCH',
                 'prior': ({'checkpoint': prior['_checkpoint'], 'checkpoint_sha256': prior['_checkpoint_sha256'],
                            'response_id': prior['response_id'], 'ledger_entry': prior['ledger_entry']} if prior else None)}
            seen[h] = u
            units.append(u)
    with gzip.open(run / 'REQUEST_BODIES.jsonl.gz', 'wt', encoding='utf-8') as h:
        for b in bodies:
            h.write(json.dumps(b, ensure_ascii=False, sort_keys=True) + '\n')
    dispatch = [u for u in units if u['source'] == 'DISPATCH']
    write_once(run / 'CANDIDATE_REQUEST_MANIFEST.json', {
        'schema': 'wattbot-native20-requests-v1', 'run_id': run.name, 'frozen_at': now(),
        'planner_freeze_sha256': file_hash(run / 'PLANNER_FREEZE.json'),
        'request_bodies_sha256': file_hash(run / 'REQUEST_BODIES.jsonl.gz'), 'records': records, 'units': units,
        'prior_run_reuse_configuration_identical': same_cfg,
        'counts': {'logical_slots': len(records), 'distinct_requests': len(units), 'to_dispatch': len(dispatch),
                   'reused_prior_run': sum(u['source'] == 'REUSE_PRIOR_RUN' for u in units)},
        'dispatch_reservation_sum_usd': str(sum((Decimal(u['reserved_usd']) for u in dispatch), Decimal(0))),
        'extraction_cache_stats': mb.xc.stats, 'provider_calls': 0, 'labels_read': False})
    return {'logical_slots': len(records), 'distinct_requests': len(units), 'to_dispatch': len(dispatch),
            'reused_prior_run': [u['question_id'] for u in units if u['source'] == 'REUSE_PRIOR_RUN']}


# --------------------------------------------------------------------------- paid: answers

async def answer(run, setup):
    run = Path(run).resolve()
    req = read(run / 'CANDIDATE_REQUEST_MANIFEST.json')
    if file_hash(run / 'REQUEST_BODIES.jsonl.gz') != req['request_bodies_sha256']:
        raise ContractError('Frozen bodies changed')
    with gzip.open(run / 'REQUEST_BODIES.jsonl.gz', 'rt', encoding='utf-8') as h:
        frozen = {(b['question_id'], b['config']): b['body'] for b in map(json.loads, h)}
    recs = {(r['question_id'], r['config']): r for r in req['records']}
    manifest, plans = ev._plans(run, allow_mock=False)
    items = {q['id']: q for q in manifest['questions']}
    from wattbot.native.answer_contract_runner import serialize_prediction
    from wattbot.native.kohaku_live import answer as parse_answer
    protocol, budget, live, limits, adapter, shared_headroom, money = setup
    rebuilt = {}
    mb = Multi()
    try:
        with offline_guard() as guard:
            await mb.open(run)
            for qid in manifest['question_ids']:
                q = Question(qid, items[qid]['question'], items[qid]['answer_unit'])
                built = await mb.build(q, plans[qid][0], run / 'context_assembly/live' / qid)
                for c in CONFIGS:
                    if digest(built[c]['body']) != recs[(qid, c)]['ledger_request_sha256'] or \
                            digest(frozen[(qid, c)]) != recs[(qid, c)]['ledger_request_sha256']:
                        raise ContractError(f'Request hash changed after freeze: {qid}/{c}; stop')
                rebuilt[qid] = built
        if guard.attempts:
            raise ContractError('Network attempted during offline rebuild')
        with ev.ProviderOnlyGuard() as pguard:
            stopped = None
            charged0 = budget.charged(budget._read())
            save(run / 'AUTHORIZATION_AND_BUDGET_RECEIPT.json', {
                'checked_at': now(), 'user_hard_ceiling_usd': str(HARD), 'working_cap_usd': str(WORKING),
                'charged_before_answers_usd': str(charged0), 'policy': 'sequential per-request reservation check',
                'route': {k: live['endpoint'].get(k) for k in ('provider_name', 'model_name', 'pricing', 'status')},
                'account_available_after_holds_usd': live['available_after_holds'],
                'shared_budget_remaining_working_usd': str(shared_headroom)})
            for qid in manifest['question_ids']:
                checkpoint = run / 'questions' / f'{qid}.json'
                if checkpoint.exists():
                    continue
                q = Question(qid, items[qid]['question'], items[qid]['answer_unit'])
                preds = []
                for u in [x for x in req['units'] if x['question_id'] == qid]:
                    cfg = u['dispatch_tag_config']
                    body = frozen[(qid, cfg)]
                    if u['source'] == 'REUSE_PRIOR_RUN':
                        prior = next(a for a in read(ROOT / u['prior']['checkpoint'])['arms']
                                     if a['request_sha256'] == u['request_sha256'])
                        if file_hash(ROOT / u['prior']['checkpoint']) != u['prior']['checkpoint_sha256']:
                            raise ContractError('Prior checkpoint changed')
                        raw, meta = prior['raw_response'], {
                            'response_id': prior['response_id'], 'ledger_entry': None,
                            'reused_from': u['prior'], 'actual_cost_usd': '0', 'original_cost_usd': prior['actual_cost_usd'],
                            'usage': prior['usage'], 'latency_seconds': prior['latency_seconds'],
                            'serving_model': prior['serving_model'], 'provider': prior['provider'],
                            'finish_reason': prior['finish_reason'], 'dispatched_at': prior['dispatched_at']}
                        prior_pred = prior['prediction']
                    else:
                        charged = budget.charged(budget._read())
                        if charged + Decimal(u['reserved_usd']) > WORKING:
                            stopped = {'question_id': qid, 'charged': str(charged), 'next_reservation': u['reserved_usd']}
                            break
                        tag = f"{protocol['run_id']}_{cfg}"
                        adapter.begin(qid, tag)
                        started = now()
                        response = adapter.call(tag, qid, limits, body, pricing_verified=True)
                        call = adapter.calls[-1]
                        if call['request_hash'] != u['request_sha256']:
                            raise ContractError(f'Wire request differed from frozen hash: {qid}/{cfg}; stop')
                        if response.get('provider') != prep.PROVIDER or response.get('model') != prep.MODEL:
                            raise ContractError('Serving provider/model changed; stop')
                        if ((call['usage'] or {}).get('completion_tokens', 0) > prep.MAX_OUTPUT or
                                money(call['actual_cost'] or 0) > Decimal(u['reserved_usd'])):
                            raise ContractError(f'Usage/cost exceeded safe assumptions: {qid}/{cfg}; stop')
                        raw = response['choices'][0]['message']['content']
                        meta = {'response_id': call['response_id'], 'ledger_entry': call['number'], 'reused_from': None,
                                'actual_cost_usd': call['actual_cost'], 'usage': call['usage'],
                                'latency_seconds': call['latency_seconds'], 'serving_model': response.get('model'),
                                'provider': response.get('provider'),
                                'finish_reason': response['choices'][0].get('finish_reason'), 'dispatched_at': started,
                                'replayed_from_run_ledger': call['replayed']}
                        prior_pred = None
                    for c in u['configs']:
                        result = await parse_answer(mb.b.module, mb.b.pipe, q, task_contract=mb.b.contract,
                                                    retrieval_override=rebuilt[qid][c]['context'], raw_response_override=raw)
                        pred = serialize_prediction(q, result, 'B')
                        if prior_pred is not None and c == 'BD_C2' and json.loads(json.dumps(pred, default=str)) != json.loads(json.dumps(prior_pred, default=str)):
                            raise ContractError(f'Re-parsed prior response differs from stored prediction: {qid}')
                        preds.append({'question_id': qid, 'config': c, 'prediction': pred, 'raw_response': raw,
                                      'raw_response_sha256': sha(raw.encode()), 'request_sha256': u['request_sha256'],
                                      'request_wire_bytes': recs[(qid, c)]['wire_bytes'],
                                      'shared_response_configs': u['configs'], 'unit_source': u['source'], **meta})
                if stopped:
                    break
                save(checkpoint, {'question_id': qid, 'cohort': items[qid]['cohort'], 'planner_queries': plans[qid][0],
                                  'predictions': preds, 'labels_read': False})
            ledger = budget._read()['entries']
            save(run / 'BUDGET_LEDGER.json', {
                'run_budget': budget.receipt(), 'physical_attempts': ledger,
                'actual_confirmed_charges_usd': str(sum((money(e.get('actual_cost', 0)) for e in ledger
                                                         if e['status'] == 'completed'), Decimal(0))),
                'unresolved_exposure_usd': str(sum((money(e['reservation_dollars']) for e in ledger
                                                    if e['status'] != 'completed'), Decimal(0))),
                'network_blocked_hosts': pguard.attempts, 'stopped_for_budget': stopped})
            if stopped:
                return {'stopped_for_budget': stopped}
            preds = [p for qid in manifest['question_ids'] for p in read(run / 'questions' / f'{qid}.json')['predictions']]
            if len(preds) != len(manifest['question_ids']) * len(CONFIGS):
                raise ContractError('Prediction set incomplete')
            path = run / 'NATIVE_PREDICTIONS.jsonl'
            path.write_text(''.join(json.dumps(x, ensure_ascii=False, sort_keys=True) + '\n' for x in preds), encoding='utf-8')
            write_once(run / 'PREDICTION_FREEZE.json', {
                'run_id': run.name, 'question_ids': manifest['question_ids'], 'prediction_count': len(preds),
                'native_predictions_sha256': file_hash(path),
                'request_manifest_sha256': file_hash(run / 'CANDIDATE_REQUEST_MANIFEST.json'),
                'labels_accessed': False, 'frozen_at': now()})
    finally:
        if hasattr(mb, 'b'):
            mb.close()
    return {'predictions': len(preds), 'ledger': budget.receipt()}


def answer_driver(run):
    """Live preflight first in a fresh process (EXECUTION_AMENDMENT_001 ordering), then answer."""
    run = Path(run).resolve()
    with ev.ProviderOnlyGuard() as guard:
        setup = ev._paid_setup(run)
    if guard.attempts:
        raise ContractError(f'Unauthorized host during live preflight: {guard.attempts}')
    return asyncio.run(answer(run, setup))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('action', choices=('freeze', 'preflight', 'ownership', 'plan', 'build', 'answer'))
    ap.add_argument('--run-dir', type=Path)
    ap.add_argument('--confirmation')
    a = ap.parse_args()
    if a.action == 'freeze':
        print(json.dumps({'run_dir': str(freeze())}))
    elif a.action == 'preflight':
        print(json.dumps(asyncio.run(preflight(a.run_dir)), indent=1))
    elif a.action == 'ownership':
        ev.record_ownership(a.run_dir, a.confirmation)
        print('ownership receipt recorded')
    elif a.action == 'plan':
        print(json.dumps(asyncio.run(plan(a.run_dir)), indent=1, default=str))
    elif a.action == 'build':
        print(json.dumps(asyncio.run(build(a.run_dir)), indent=1))
    elif a.action == 'answer':
        print(json.dumps(answer_driver(a.run_dir), indent=1, default=str))


if __name__ == '__main__':
    try:
        main()
    except Exception as exc:
        print(f'{type(exc).__name__}: {exc}', file=sys.stderr)
        raise SystemExit(2)
