"""User-authorized continuation of native20_594263ff_754f7500 after a provider connection reset (ledger entry 20).

User decision (2026-11-24): "Continuation run + 1 retry". The parent run's ledger blocks further dispatch by design,
so a new run-scoped ledger is created. Everything evaluative is inherited byte-for-byte from the parent:
FROZEN_QUESTION_MANIFEST, planner outputs, PLANNER_FREEZE, CANDIDATE_REQUEST_MANIFEST and REQUEST_BODIES (hash-checked).
Answer sources per distinct request:
  REUSE_PRIOR_RUN   as in the parent (earlier native run, byte-identical request + identical inference configuration)
  PARENT_LEDGER     completed parent ledger entries 17-19 (archived request digest must equal the frozen hash)
  DISPATCH          new call under this run's ledger; q565/BD_C2_F_V is the single authorised retry of parent entry 20
Budget: hard $0.18 = working $0.13 + $0.05 reserve (= $0.20 total minus parent charges $0.0055 minus the parent's unknown
entry-20 liability bound $0.0091, rounded down). Sequential per-request reservation check, as in the parent.
Phases: freeze | preflight | ownership | answer
"""
from __future__ import annotations

import argparse
import asyncio
from decimal import Decimal
import gzip
import json
from pathlib import Path
import shutil
import sys

ROOT = Path(__file__).resolve().parents[2]
for extra in (ROOT, ROOT / 'repro/stage8d', ROOT / 'repro/stage8f'):
    sys.path.insert(0, str(extra))

from repro.native20 import run20 as r20  # noqa: E402
from repro.native_a_vs_bd_c2 import eval as ev  # noqa: E402
from repro.native_a_vs_bd_c2.eval import (ContractError, Question, digest, file_hash, now, offline_guard, prep, read,  # noqa: E402
                                          save, sha, write_once)

PARENT = ROOT / 'outputs/research/native20_eval/native20_594263ff_754f7500'
PARENT_ALLOC = ROOT / 'outputs/research/backbone_api_budget/allocations/canonical_native20_594263ff_754f7500'
HARD, RESERVE = Decimal('0.18'), Decimal('0.05')
WORKING = HARD - RESERVE
INHERIT = ('FROZEN_QUESTION_MANIFEST.json', 'PLANNER_FREEZE.json', 'CANDIDATE_REQUEST_MANIFEST.json',
           'REQUEST_BODIES.jsonl.gz')
USER_DECISION = ('User answer (2026-11-24) to the post-failure question: "Continuation run + 1 retry (Recommended)": '
                 'new run-scoped ledger reusing the frozen planners and exact frozen request bodies for the remaining '
                 'requests, retrying q565/BD_C2_F_V once, hard cap $0.18 so the experiment total stays within the '
                 'authorised $0.20.')


def parent_ledger():
    return read(PARENT_ALLOC / 'global_budget.json')['entries']


def classify(units, parent_protocol):
    tag = lambda c: f"{parent_protocol['run_id']}_{c}"  # noqa: E731
    done = {(e['candidate'], e['question_id']): e for e in parent_ledger() if e['status'] == 'completed'}
    failed = {(e['candidate'], e['question_id']): e for e in parent_ledger() if e['status'] != 'completed'}
    out = []
    for u in units:
        u = dict(u)
        key = (tag(u['dispatch_tag_config']), u['question_id'])
        if u['source'] == 'REUSE_PRIOR_RUN':
            pass
        elif key in done:
            e = done[key]
            req = read(PARENT_ALLOC / f"request-{e['number']:04d}.json")
            if e['request_hash'] != u['request_sha256'] or digest(req) != u['request_sha256']:
                raise ContractError(f'Parent ledger request does not match frozen hash: {key}')
            u['source'], u['parent_entry'] = 'PARENT_LEDGER', e['number']
        else:
            u['source'] = 'DISPATCH'
            if key in failed:
                u['retry_of_parent_entry'] = failed[key]['number']
        out.append(u)
    return out


def freeze():
    pp = read(PARENT / 'protocol.json')
    req = read(PARENT / 'CANDIDATE_REQUEST_MANIFEST.json')
    if file_hash(PARENT / 'REQUEST_BODIES.jsonl.gz') != req['request_bodies_sha256']:
        raise ContractError('Parent request bodies changed')
    units = classify(req['units'], pp)
    dispatch = [u for u in units if u['source'] == 'DISPATCH']
    if sum('retry_of_parent_entry' in u for u in dispatch) != 1:
        raise ContractError('Exactly one authorised retry expected')
    run_id = 'native20c_' + sha(json.dumps(units, sort_keys=True).encode())[:8] + '_' + file_hash(Path(__file__))[:8]
    run = r20.OUT_BASE / run_id
    if run.exists():
        raise ContractError(f'Run directory exists: {run}')
    run.mkdir(parents=True)
    for name in INHERIT:
        shutil.copyfile(PARENT / name, run / name)
    shutil.copytree(PARENT / 'planner', run / 'planner')
    (run / 'questions').mkdir()
    tags = {c: f'{run_id}_{c}' for c in r20.CONFIGS}
    maximum = len(dispatch)
    protocol = dict(pp, run_id=run_id, task=pp['task'] + ' [continuation after provider connection reset]',
                    cohort='development-manifest:' + run.relative_to(ROOT).as_posix(),
                    cohort_manifest=str((run / 'FROZEN_QUESTION_MANIFEST.json').resolve()),
                    cohort_manifest_sha256=file_hash(run / 'FROZEN_QUESTION_MANIFEST.json'),
                    planner_required_question_ids=[], native_tag=tags['BD_C2'], planner_tag=f'{run_id}_planner',
                    permitted_candidates=[tags[c] for c in r20.CONFIGS],
                    candidate_call_limits={tags[c]: 1 for c in r20.CONFIGS},
                    source_hashes=dict(pp['source_hashes'], **{str((ROOT / 'repro/native20/continue20.py').resolve()):
                                                               file_hash(ROOT / 'repro/native20/continue20.py')}),
                    forecast={'maximum_physical_requests': maximum, 'required_working_cap': str(WORKING),
                              'required_total_allocation': str(HARD), 'reserve': str(RESERVE),
                              'user_hard_ceiling_usd': '0.20 (experiment total incl. parent)'},
                    continuation={'parent_run': str(PARENT.relative_to(ROOT)), 'parent_protocol_sha256': file_hash(PARENT / 'protocol.json'),
                                  'parent_ledger_sha256': file_hash(PARENT_ALLOC / 'global_budget.json'),
                                  'inherited_sha256': {n: file_hash(run / n) for n in INHERIT},
                                  'parent_charges_usd': str(sum((Decimal(e['actual_cost']) for e in parent_ledger()
                                                                 if e['status'] == 'completed'), Decimal(0))),
                                  'parent_unknown_liability_bound_usd': str(sum((Decimal(e['reservation_dollars'])
                                                                                 for e in parent_ledger() if e['status'] != 'completed'), Decimal(0))),
                                  'balance_reconciliation': sorted(p.name for p in PARENT.glob('BALANCE_SNAPSHOT_*.json')),
                                  'user_decision': USER_DECISION, 'units': units})
    write_once(run / 'protocol.json', protocol)
    write_once(run / 'authorization.json', {
        'schema': 1, 'authorized': True, 'confirmation_source': 'explicit_user_confirmation',
        'confirmation': 'User messages for this experiment: "' + r20.USER_AUTHORIZATION + '" and ' + USER_DECISION,
        'workspace': str(ROOT.resolve()), 'output': str(run.resolve()), 'protocol_sha256': file_hash(run / 'protocol.json'),
        'question_ids': protocol['question_ids'], 'limits': protocol['limits'], 'provider': prep.PROVIDER,
        'permitted_candidates': protocol['permitted_candidates'], 'candidate_call_limits': protocol['candidate_call_limits'],
        'maximum_physical_requests': maximum, 'working_cap': str(WORKING), 'hard_cap': str(HARD), 'reserve': str(RESERVE),
        'budget_mode': 'bounded_incremental', 'maximum_actual_spend_usd': str(HARD),
        'note': 'Continuation of native20_594263ff_754f7500; one retry (q565/BD_C2_F_V); no planner calls.'})
    return run, {'dispatch': maximum, 'units': {s: sum(u['source'] == s for u in units)
                                                 for s in ('REUSE_PRIOR_RUN', 'PARENT_LEDGER', 'DISPATCH')}}


async def preflight(run):
    """Offline: rebuild all 60 requests and require equality with the inherited frozen hashes."""
    run = Path(run).resolve()
    protocol = read(run / 'protocol.json')
    req = read(run / 'CANDIDATE_REQUEST_MANIFEST.json')
    recs = {(r['question_id'], r['config']): r['ledger_request_sha256'] for r in req['records']}
    manifest, plans = ev._plans(run, allow_mock=False)
    mismatches = []
    with offline_guard() as guard:
        mb = await r20.Multi().open(run)
        try:
            for item in manifest['questions']:
                q = Question(item['id'], item['question'], item['answer_unit'])
                built = await mb.build(q, plans[q.id][0], run / 'context_assembly/offline_preflight' / q.id)
                mismatches += [(q.id, c) for c in r20.CONFIGS if digest(built[c]['body']) != recs[(q.id, c)]]
        finally:
            mb.close()
    passed = not mismatches and not guard.attempts
    write_once(run / 'LOCAL_PREFLIGHT.json', {'run_id': run.name, 'checked_at': now(), 'rebuilt': len(recs),
                                              'mismatches': mismatches, 'network_connection_attempts': guard.attempts,
                                              'provider_calls': 0, 'labels_read': False, 'passed': passed})
    if not passed:
        raise ContractError(f'Continuation preflight failed: {mismatches or guard.attempts}')
    write_once(run / 'offline_validation.json', {
        'passed': True, 'protocol_sha256': file_hash(run / 'protocol.json'), 'source_digest': digest(protocol['source_hashes']),
        'local_preflight_sha256': file_hash(run / 'LOCAL_PREFLIGHT.json'), 'question_count': len(manifest['questions']),
        'real_local_retrieval': True, 'provider_calls': 0, 'labels_read': False})
    fid = read(PARENT / 'FIDELITY_RECEIPT.json')
    write_once(run / 'FIDELITY_RECEIPT.json', dict(fid, run_id=run.name, protocol_sha256=file_hash(run / 'protocol.json'),
                                                   permitted_candidates=protocol['permitted_candidates'],
                                                   source_hashes=protocol['source_hashes']))
    return {'rebuilt': len(recs), 'passed': passed}


async def answer(run, setup):
    run = Path(run).resolve()
    protocol, budget, live, limits, adapter, shared_headroom, money = setup
    req = read(run / 'CANDIDATE_REQUEST_MANIFEST.json')
    units = protocol['continuation']['units']
    with gzip.open(run / 'REQUEST_BODIES.jsonl.gz', 'rt', encoding='utf-8') as h:
        frozen = {(b['question_id'], b['config']): b['body'] for b in map(json.loads, h)}
    recs = {(r['question_id'], r['config']): r for r in req['records']}
    manifest, plans = ev._plans(run, allow_mock=False)
    items = {q['id']: q for q in manifest['questions']}
    from repro.stage9.native_ab_runner import serialize_prediction
    from wattbot.kohaku_live import answer as parse_answer
    mb = r20.Multi()
    rebuilt = {}
    try:
        with offline_guard() as guard:
            await mb.open(run)
            for qid in manifest['question_ids']:
                q = Question(qid, items[qid]['question'], items[qid]['answer_unit'])
                built = await mb.build(q, plans[qid][0], run / 'context_assembly/live' / qid)
                for c in r20.CONFIGS:
                    if digest(built[c]['body']) != recs[(qid, c)]['ledger_request_sha256']:
                        raise ContractError(f'Request hash changed: {qid}/{c}; stop')
                rebuilt[qid] = built
        if guard.attempts:
            raise ContractError('Network attempted during offline rebuild')
        stopped = None
        with ev.ProviderOnlyGuard() as pguard:
            for qid in manifest['question_ids']:
                ck = run / 'questions' / f'{qid}.json'
                if ck.exists():
                    continue
                q = Question(qid, items[qid]['question'], items[qid]['answer_unit'])
                preds = []
                for u in [x for x in units if x['question_id'] == qid]:
                    cfg = u['dispatch_tag_config']
                    prior_pred = None
                    if u['source'] == 'REUSE_PRIOR_RUN':
                        if file_hash(ROOT / u['prior']['checkpoint']) != u['prior']['checkpoint_sha256']:
                            raise ContractError('Prior checkpoint changed')
                        p = next(a for a in read(ROOT / u['prior']['checkpoint'])['arms'] if a['request_sha256'] == u['request_sha256'])
                        raw, prior_pred = p['raw_response'], p['prediction']
                        meta = {'response_id': p['response_id'], 'ledger_entry': None, 'reused_from': u['prior'],
                                'actual_cost_usd': '0', 'original_cost_usd': p['actual_cost_usd'], 'usage': p['usage'],
                                'latency_seconds': p['latency_seconds'], 'serving_model': p['serving_model'],
                                'provider': p['provider'], 'finish_reason': p['finish_reason']}
                    elif u['source'] == 'PARENT_LEDGER':
                        n = u['parent_entry']
                        e = next(x for x in parent_ledger() if x['number'] == n)
                        resp = read(PARENT_ALLOC / f'response-{n:04d}.json')
                        if (e['status'] != 'completed' or e['request_hash'] != u['request_sha256'] or
                                resp.get('provider') != prep.PROVIDER or resp.get('model') != prep.MODEL):
                            raise ContractError(f'Parent ledger entry invalid: {n}')
                        raw = resp['choices'][0]['message']['content']
                        meta = {'response_id': resp.get('id'), 'ledger_entry': f'parent:{n}', 'reused_from': None,
                                'actual_cost_usd': '0', 'original_cost_usd': e['actual_cost'], 'usage': e['usage'],
                                'latency_seconds': e.get('seconds'), 'serving_model': resp.get('model'),
                                'provider': resp.get('provider'), 'finish_reason': resp['choices'][0].get('finish_reason')}
                    else:
                        charged = budget.charged(budget._read())
                        if charged + Decimal(u['reserved_usd']) > WORKING:
                            stopped = {'question_id': qid, 'charged': str(charged), 'next_reservation': u['reserved_usd']}
                            break
                        tag = f"{protocol['run_id']}_{cfg}"
                        adapter.begin(qid, tag)
                        started = now()
                        response = adapter.call(tag, qid, limits, frozen[(qid, cfg)], pricing_verified=True)
                        call = adapter.calls[-1]
                        if call['request_hash'] != u['request_sha256']:
                            raise ContractError(f'Wire request differs from frozen hash: {qid}/{cfg}; stop')
                        if response.get('provider') != prep.PROVIDER or response.get('model') != prep.MODEL:
                            raise ContractError('Serving provider/model changed; stop')
                        if ((call['usage'] or {}).get('completion_tokens', 0) > prep.MAX_OUTPUT or
                                money(call['actual_cost'] or 0) > Decimal(u['reserved_usd'])):
                            raise ContractError(f'Usage/cost exceeded safe assumptions: {qid}/{cfg}; stop')
                        raw = response['choices'][0]['message']['content']
                        meta = {'response_id': call['response_id'], 'ledger_entry': call['number'], 'reused_from': None,
                                'actual_cost_usd': call['actual_cost'], 'usage': call['usage'],
                                'latency_seconds': call['latency_seconds'], 'serving_model': response.get('model'),
                                'provider': response.get('provider'), 'finish_reason': response['choices'][0].get('finish_reason'),
                                'dispatched_at': started, 'retry_of_parent_entry': u.get('retry_of_parent_entry')}
                    for c in u['configs']:
                        result = await parse_answer(mb.b.module, mb.b.pipe, q, task_contract=mb.b.contract,
                                                    retrieval_override=rebuilt[qid][c]['context'], raw_response_override=raw)
                        pred = serialize_prediction(q, result, 'B')
                        if prior_pred is not None and c == 'BD_C2' and \
                                json.loads(json.dumps(pred, default=str)) != json.loads(json.dumps(prior_pred, default=str)):
                            raise ContractError(f'Re-parsed prior response differs from stored prediction: {qid}')
                        preds.append({'question_id': qid, 'config': c, 'prediction': pred, 'raw_response': raw,
                                      'raw_response_sha256': sha(raw.encode()), 'request_sha256': u['request_sha256'],
                                      'request_wire_bytes': recs[(qid, c)]['wire_bytes'], 'shared_response_configs': u['configs'],
                                      'unit_source': u['source'], **meta})
                if stopped:
                    break
                save(ck, {'question_id': qid, 'cohort': items[qid]['cohort'], 'planner_queries': plans[qid][0],
                          'predictions': preds, 'labels_read': False})
            own = budget._read()['entries']
            parent = parent_ledger()
            all_charged = sum((money(e['actual_cost']) for e in parent + own if e['status'] == 'completed'), Decimal(0))
            save(run / 'BUDGET_LEDGER.json', {
                'run_budget': budget.receipt(), 'physical_attempts': parent + own,
                'parent_attempts': len(parent), 'continuation_attempts': len(own),
                'actual_confirmed_charges_usd': str(all_charged),
                'unresolved_exposure_usd': str(sum((money(e['reservation_dollars']) for e in parent + own
                                                    if e['status'] != 'completed'), Decimal(0))),
                'experiment_hard_cap_usd': '0.20', 'network_blocked_hosts': pguard.attempts, 'stopped_for_budget': stopped})
        if stopped:
            return {'stopped_for_budget': stopped}
        preds = [p for qid in manifest['question_ids'] for p in read(run / 'questions' / f'{qid}.json')['predictions']]
        if len(preds) != len(manifest['question_ids']) * len(r20.CONFIGS):
            raise ContractError('Prediction set incomplete')
        path = run / 'NATIVE_PREDICTIONS.jsonl'
        path.write_text(''.join(json.dumps(x, ensure_ascii=False, sort_keys=True) + '\n' for x in preds), encoding='utf-8')
        write_once(run / 'PREDICTION_FREEZE.json', {
            'run_id': run.name, 'question_ids': manifest['question_ids'], 'prediction_count': len(preds),
            'native_predictions_sha256': file_hash(path), 'request_manifest_sha256': file_hash(run / 'CANDIDATE_REQUEST_MANIFEST.json'),
            'labels_accessed': False, 'frozen_at': now()})
    finally:
        if hasattr(mb, 'b'):
            mb.close()
    return {'predictions': len(preds), 'ledger': budget.receipt()}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('action', choices=('freeze', 'preflight', 'ownership', 'answer'))
    ap.add_argument('--run-dir', type=Path)
    ap.add_argument('--confirmation')
    a = ap.parse_args()
    if a.action == 'freeze':
        run, info = freeze()
        print(json.dumps({'run_dir': str(run), **info}))
    elif a.action == 'preflight':
        print(json.dumps(asyncio.run(preflight(a.run_dir))))
    elif a.action == 'ownership':
        ev.record_ownership(a.run_dir, a.confirmation)
        print('ownership receipt recorded')
    else:
        run = a.run_dir.resolve()
        with ev.ProviderOnlyGuard() as g:
            setup = ev._paid_setup(run)
        if g.attempts:
            raise ContractError(f'Unauthorized host: {g.attempts}')
        print(json.dumps(asyncio.run(answer(run, setup)), indent=1, default=str))


if __name__ == '__main__':
    try:
        main()
    except Exception as exc:
        print(f'{type(exc).__name__}: {exc}', file=sys.stderr)
        raise SystemExit(2)
