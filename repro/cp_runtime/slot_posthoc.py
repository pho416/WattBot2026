"""Apply the answer-slot boundary verifier to ALREADY-GENERATED submission predictions (no retrieval/planner/M1 rerun).

  python -m repro.cp_runtime.slot_posthoc --predictions MERGED_PREDICTIONS.jsonl --questions data/raw/test_Q.csv --shape-requests requests.jsonl \
         --out DIR --budget-usd 0.02 [--dry-run]

Own ledger/checkpoint under --out (never the submission's). Only records whose deterministic gate fires cost a call (<=1 each). The output
MERGED_PREDICTIONS_slot.jsonl keeps every record byte-identical except ``prediction.answer_value`` of the trimmed ones; ``slot_posthoc_receipts.jsonl``
logs every decision. --dry-run lists the gated records and the proposed option B without any call.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MAX_RESERVATION = Decimal('0.041845')


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--predictions', required=True); ap.add_argument('--questions', default=str(ROOT / 'data/raw/test_Q.csv'))
    ap.add_argument('--shape-requests', help='a requests.jsonl whose first m1:1 request supplies the model/provider/params shape')
    ap.add_argument('--out', required=True); ap.add_argument('--budget-usd', default='0.02'); ap.add_argument('--dry-run', action='store_true')
    a = ap.parse_args(argv)
    sys.path.insert(0, str(ROOT))
    from wattbot.cp_slot_verifier import applies, edge_trim, apply_slot_verifier
    rows = {r['id']: r for r in csv.DictReader(open(a.questions, encoding='utf-8-sig', newline=''))}
    recs = [json.loads(l) for l in open(a.predictions) if l.strip()]
    gated = []
    for r in recs:
        row = rows[r['question_id']]; unit = (row.get('answer_unit') or 'is_blank').strip() or 'is_blank'
        av = str((r.get('prediction') or {}).get('answer_value') or '')
        if applies(row['question'], unit) and edge_trim(row['question'], av):
            gated.append((r['question_id'], av, edge_trim(row['question'], av)))
    print(f'{len(recs)} predictions, {len(gated)} gated')
    for g in gated:
        print('  ', g)
    if a.dry_run:
        return 0
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    shape = None
    for l in open(a.shape_requests):
        x = json.loads(l)
        if x['stage'] == 'm1:1':
            shape = x['request']; break
    if shape is None:
        raise SystemExit('no m1:1 request found for the request shape')
    from repro.stage15.stage15_runner import _load_openrouter_key
    from repro.cp_runtime.run_profile import http_transport
    from repro.cp_runtime.profiles import CPProfileRun
    cap = Decimal(a.budget_usd) + MAX_RESERVATION
    runner = CPProfileRun(out_dir=out, cap=cap, transport=http_transport(_load_openrouter_key()), existing_reservation=Decimal(0))
    done = {}
    rp = out / 'slot_posthoc_receipts.jsonl'
    if rp.exists():
        done = {json.loads(l)['question_id']: json.loads(l) for l in rp.read_text().splitlines() if l.strip()}
    final = []
    for r in recs:
        q = r['question_id']; row = rows[q]; unit = (row.get('answer_unit') or 'is_blank').strip() or 'is_blank'
        p = r.get('prediction') or {}
        if q not in done:
            raw = json.dumps({'explanation': p.get('explanation'), 'answer': p.get('answer'), 'answer_value': p.get('answer_value'), 'ref_id': p.get('ref_id')})
            new_raw, rc = apply_slot_verifier(shape, raw, row['question'], unit,
                                              dispatch=lambda body, q=q: runner._dispatch(body, qid=q, stage='slot:0')[0])
            done[q] = {'question_id': q, 'status': rc['status'], 'choice': rc.get('choice'), 'option_a': rc.get('option_a'), 'option_b': rc.get('option_b'),
                       'new_answer_value': json.loads(new_raw).get('answer_value') if rc['applied'] else None}
            if rc['status'] != 'not_applicable':
                with rp.open('a') as f:
                    f.write(json.dumps(done[q], ensure_ascii=False) + '\n')
            else:
                done[q] = {**done[q], 'skip': True}
        d = done[q]
        if d.get('new_answer_value'):
            r = {**r, 'prediction': {**p, 'answer_value': d['new_answer_value']}, 'slot_posthoc': d}
        final.append(r)
    (out / (Path(a.predictions).stem + '_slot.jsonl')).write_text(''.join(json.dumps(x, ensure_ascii=False, default=str) + '\n' for x in final))
    print('applied', sum(1 for x in final if 'slot_posthoc' in x), 'of', len(gated), 'gated;', json.dumps(runner.ledger.summary()))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
