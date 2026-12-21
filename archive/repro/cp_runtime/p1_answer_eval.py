"""Answer-level evaluation of pilot Arm B (live P1 + guard contexts) with the unchanged candidate_v2 answer stage.

Uses the saved Arm B CP request (no P0/P1 regeneration) and the existing run_cp_answer_stage (Scope v2, tolerance E5, Layer 2) through the
existing budgeted dispatch (full-context reservation, cumulative cap). One question per process; each completed question is persisted
immediately; no retries. Exit codes: 0 ok, 5 execution/integrity/budget failure.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from decimal import Decimal
from pathlib import Path

from wattbot.pipeline.runtime import CPProfileRun
from wattbot.grounding.citation_packet import CITATION_VERIFIER_SYSTEM
from wattbot.generation.answer_stage import run_cp_answer_stage

def answer_stage(run: CPProfileRun, request: dict, row: dict, metadata_index: dict) -> dict:
    """Exactly the answer-stage call of profiles.run_profile_case for candidate_v2 (kept in sync by a test)."""
    from wattbot.generation.native_answer import parse_native_answer
    from wattbot.pipeline.builder import validate_and_ground_citations
    qid, counter = row['id'], {'n': 0}

    def dispatch(body):
        counter['n'] += 1
        is_l2 = body['messages'][0]['content'] == CITATION_VERIFIER_SYSTEM
        response, _ = run._dispatch(body, qid=qid, stage=f"{'layer2' if is_l2 else 'm1'}:{counter['n']}")
        return response
    return run_cp_answer_stage(request, row['question'], row.get('answer_unit') or 'is_blank', candidate_v2=True, metadata_index=metadata_index,
                               dispatch=dispatch, parse_native_answer=parse_native_answer,
                               validate_and_ground_citations=validate_and_ground_citations, serialize=lambda g: g)


def load_arm_b(build_dir: Path) -> tuple[dict, dict]:
    rec = json.loads((Path(build_dir) / 'checkpoint_validate_dry_run.jsonl').read_text().splitlines()[0])
    return rec['final_request'], rec['receipt']


def run_question(*, qid: str, row: dict, build_b: Path, build_a: Path, arm_a_request_sha256: str, out_dir: Path, transport,
                 cap: str, floor: str, metadata_index: dict, scope_version: str = 'v2', stage1: dict | None = None) -> dict:
    out_dir = Path(out_dir); out_dir.mkdir(parents=True, exist_ok=True)
    request, receipt = load_arm_b(build_b)
    _, receipt_a = load_arm_b(build_a)
    if receipt_a['final_request_sha256'] != arm_a_request_sha256:
        raise ValueError('Arm A context identity differs from the completed 59-question evaluation')
    run = CPProfileRun(out_dir=out_dir, cap=Decimal(cap), transport=transport, existing_reservation=Decimal(floor))
    routing_info = None
    if scope_version == 'conditional_v21':
        # stage 1 = the saved Scope v2 trajectory (not re-run); run ONE Scope v2.1 stage only if both gates hold
        from wattbot.generation.conditional_scope import routing
        routing_info = routing(row.get('answer_unit'), {'decision': stage1['selection_decision'], 'stopped_at': stage1['stopped_at']})
        routing_info['stage1_saved'] = {k: stage1[k] for k in ('answer_value', 'refs', 'score', 'sample_count', 'selection_decision')}
        if not routing_info['eligible']:
            rec = {'question_id': qid, 'arm': 'B', 'scope_version': scope_version, 'scope_routing': routing_info, 'skipped_not_eligible': True, 'calls': 0, 'actual_cost_usd': '0'}
            with (out_dir / 'p1_answer_eval.jsonl').open('a', encoding='utf8') as f:
                f.write(json.dumps(rec, ensure_ascii=False, default=str) + '\n')
            return rec
        scope_version = 'v2.1'
    if scope_version == 'v2.1':
        from wattbot.generation.scope_prompt import make_scope_v21_request
        request = make_scope_v21_request(request, enabled=True)      # v2 + addendum; run_cp_answer_stage then leaves it as is
    elif scope_version == 'v3':
        from wattbot.generation.scope_prompt import make_scope_v3_request
        request = make_scope_v3_request(request, enabled=True)       # replaces the whole v2/v2.1 block
    elif scope_version != 'v2':
        raise ValueError(f'unknown scope version {scope_version!r}')
    out = answer_stage(run, request, row, metadata_index)
    entries = [e for e in run.ledger._read()['entries'] if e['question_id'] == qid]
    rec = {'question_id': qid, 'arm': 'B', 'arm_B_request_sha256': receipt['final_request_sha256'], 'arm_A_request_sha256': receipt_a['final_request_sha256'],
           'arm_A_identity_verified': True, 'scope_version': scope_version, 'scope_routing': routing_info, 'wire_bytes': receipt['final_wire_bytes'], 'selected_index': out['selected_index'], 'selection': out['selection'],
           'layer2': out['layer2'], 'sample_count': len(out['samples']), 'prediction': out['output'], 'final_grounding': out['final_grounding'],
           'calls': len(entries), 'm1_calls': sum(e['arm_id'].startswith('m1') for e in entries), 'layer2_calls': sum(e['arm_id'].startswith('layer2') for e in entries),
           'actual_cost_usd': str(sum(Decimal(str(e['actual_cost_usd'])) for e in entries if e['status'] == 'completed'))}
    with (out_dir / 'p1_answer_eval.jsonl').open('a', encoding='utf8') as f:
        f.write(json.dumps(rec, ensure_ascii=False, default=str) + '\n')
    return rec


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--qid', required=True); ap.add_argument('--pilot-dir', required=True); ap.add_argument('--out', required=True)
    ap.add_argument('--cap-usd', default='1.000'); ap.add_argument('--existing-reservation-usd', required=True); ap.add_argument('--arm-a-identity', required=True, help='JSON {qid: Arm A final request sha256 from the completed 59-question evaluation}')
    ap.add_argument('--scope-version', choices=['v2', 'v2.1', 'v3', 'conditional_v21'], default='v2'); ap.add_argument('--stage1-results', help='DEV results JSON holding the saved Scope v2 trajectories (conditional_v21)'); ap.add_argument('--live', action='store_true'); ap.add_argument('--i-authorize-paid-calls', action='store_true')
    a = ap.parse_args(argv)
    if not (a.live and a.i_authorize_paid_calls):
        raise SystemExit('refusing: paid dispatch needs both --live and --i-authorize-paid-calls')
    out = Path(a.out)
    prior = out / 'p1_answer_eval.jsonl'
    if prior.exists() and any(json.loads(l)['question_id'] == a.qid for l in prior.read_text().splitlines() if l.strip()):
        print(a.qid, 'already completed; skipping'); return 0
    from wattbot.pipeline.run import http_transport
    from wattbot.pipeline.builder import load_metadata_index
    key = os.environ.get('OPENROUTER_API_KEY')
    if not key:
        raise SystemExit('OPENROUTER_API_KEY is not set')
    pilot = Path(a.pilot_dir); man = json.loads((pilot / 'PILOT_MANIFEST.json').read_text())
    row = next(r for r in man['rows'] if r['id'] == a.qid)
    a_sha = json.loads(Path(a.arm_a_identity).read_text())[a.qid]
    try:
        rec = run_question(qid=a.qid, row=row, build_b=pilot / f'build_IN_{a.qid}_B', build_a=pilot / f'build_IN_{a.qid}_A', arm_a_request_sha256=a_sha, out_dir=out,
                           transport=http_transport(key), cap=a.cap_usd, floor=a.existing_reservation_usd, metadata_index=load_metadata_index(), scope_version=a.scope_version,
                           stage1=({r['qid']: r for r in json.loads(Path(a.stage1_results).read_text())}[a.qid] if a.stage1_results else None))
    except BaseException as exc:  # noqa: BLE001
        print('STOP: execution/integrity/budget failure:', repr(exc)); return 5
    print(json.dumps({k: rec[k] for k in ('question_id', 'sample_count', 'm1_calls', 'layer2_calls', 'actual_cost_usd')}), '| answer:', rec['prediction'].get('answer_value'))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
