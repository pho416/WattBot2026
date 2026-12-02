import copy
import csv
import json
from pathlib import Path

import pytest

from repro.cp_runtime import slot_posthoc as sp
from repro.cp_runtime.mock_pipeline import MODEL
from wattbot.common import digest

Q = 'Power purchase agreements are an economy-wide effect that enables what to be expanded globally?'


def _plain_request(qid):
    return {'model': MODEL, 'messages': [{'role': 'system', 'content': 'sys'}, {'role': 'user', 'content': f'[ref_id=dodge2022] ctx {qid}\n\nReturn STRICT JSON'}],
            'max_tokens': 8192, 'stream': False, 'usage': {'include': True}, 'temperature': 0, 'reasoning': {'effort': 'medium'}, 'provider': {'allow_fallbacks': False}}


def _make_submission(tmp_path, shards=2, tamper=None):
    sub = tmp_path / 'sub'; rows = []
    for i in range(shards):
        rd = sub / f'shard_{i}' / 'run'; rd.mkdir(parents=True)
        qid = f'q00{i}'
        question = Q if i == 0 else 'Which technique was used?'
        av = 'global renewable energy capacity' if i == 0 else 'neural architecture search'
        plain = _plain_request(qid)
        eff = copy.deepcopy(plain); eff['messages'][0]['content'] += sp.SCOPE_MARKER + ' scope text'
        eff['provider'] = {'allow_fallbacks': False, 'only': ['wafer/us']}
        rec = {'question_id': qid, 'status': 'completed', 'request_sha256': digest(plain) if tamper != qid else 'bad', 'receipt': {'visible_ref_ids': ['dodge2022']},
               'prediction': {'answer': f'It is {av}.', 'answer_value': av, 'explanation': 'e', 'ref_id': ['dodge2022'], 'ref_url': ['u'], 'supporting_materials': 's'}}
        (rd / 'mock_predictions.jsonl').write_text(json.dumps(rec) + '\n')
        (rd / 'requests.jsonl').write_text(json.dumps({'stage': 'm1:1', 'question_id': qid, 'request': eff}) + '\n')
        (rd / 'EFFECTIVE_CONFIG.json').write_text(json.dumps({'fingerprint': '7c9078d4' + 'a' * 56}))
        rows.append({'id': qid, 'question': question, 'answer_unit': 'is_blank'})
    qcsv = tmp_path / 'q.csv'
    with qcsv.open('w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=['id', 'question', 'answer_unit']); w.writeheader(); w.writerows(rows)
    return sub, qcsv


def _transport(choice):
    def send(body):
        return {'provider': 'Wafer', 'model': MODEL, 'usage': {'cost': 0.0002},
                'choices': [{'finish_reason': 'stop', 'message': {'content': json.dumps({'choice': choice, 'reason': 'r'})}}]}
    return send


def test_dry_run_reads_every_shard_and_changes_nothing(tmp_path, capsys):
    sub, qcsv = _make_submission(tmp_path)
    before = {p: p.read_bytes() for p in sub.rglob('*') if p.is_file()}
    assert sp.main(['--submission-dir', str(sub), '--out', str(tmp_path / 'o'), '--questions', str(qcsv), '--dry-run']) == 0
    text = capsys.readouterr().out
    assert '2 predictions' in text and '1 gated' in text and 'q000' in text
    assert before == {p: p.read_bytes() for p in sub.rglob('*') if p.is_file()} and not (tmp_path / 'o').exists()


def test_apply_changes_only_answer_value_with_provenance_and_keeps_original(tmp_path):
    sub, qcsv = _make_submission(tmp_path)
    out = tmp_path / 'post'
    sp.main(['--submission-dir', str(sub), '--out', str(out), '--questions', str(qcsv), '--budget-usd', '0.02'], transport=_transport('B'))
    recs = {json.loads(l)['question_id']: json.loads(l) for l in (out / 'POSTPROC_PREDICTIONS.jsonl').read_text().splitlines()}
    assert recs['q000']['prediction']['answer_value'] == 'renewable energy capacity' and recs['q000']['slot_posthoc']['original_answer_value'] == 'global renewable energy capacity'
    assert recs['q001']['prediction']['answer_value'] == 'neural architecture search' and 'slot_posthoc' not in recs['q001']
    orig = json.loads((sub / 'shard_0/run/mock_predictions.jsonl').read_text())
    for k in orig['prediction']:
        if k != 'answer_value':
            assert recs['q000']['prediction'][k] == orig['prediction'][k]
    assert orig['prediction']['answer_value'] == 'global renewable energy capacity'          # original untouched
    cfg = json.loads((out / 'POSTPROC_CONFIG.json').read_text())
    assert cfg['generation_fingerprint'].startswith('7c9078d4') and cfg['postprocessing_fingerprint'].startswith('acd1ffb2') and cfg['applied'] == ['q000']
    receipt = json.loads((out / 'slot_posthoc_receipts.jsonl').read_text().splitlines()[0])
    assert receipt['shard_run_dir'] == 'shard_0/run' and receipt['original_request_sha256'] and receipt['choice'] == 'B' and cfg['total_cost_usd'] > 0
    assert (out / 'postproc_submission.csv').exists()


def test_identity_mismatch_is_skipped_and_incomplete_or_unbudgeted_runs_refuse(tmp_path):
    sub, qcsv = _make_submission(tmp_path, tamper='q000')
    out = tmp_path / 'post'
    sp.main(['--submission-dir', str(sub), '--out', str(out), '--questions', str(qcsv), '--budget-usd', '0.02'], transport=_transport('B'))
    rc = json.loads((out / 'slot_posthoc_receipts.jsonl').read_text().splitlines()[0])
    assert rc['status'] == 'skipped_identity' and not rc['applied']
    assert json.loads((out / 'POSTPROC_PREDICTIONS.jsonl').read_text().splitlines()[0])['prediction']['answer_value'] == 'global renewable energy capacity'
    sub2, qcsv2 = _make_submission(tmp_path / 'b')
    with pytest.raises(SystemExit):
        sp.main(['--submission-dir', str(sub2), '--out', str(tmp_path / 'x'), '--questions', str(qcsv2)])          # paid run without a budget
    (sub2 / 'shard_1/run/mock_predictions.jsonl').unlink()
    with pytest.raises(SystemExit):
        sp.main(['--submission-dir', str(sub2), '--out', str(tmp_path / 'y'), '--questions', str(qcsv2), '--budget-usd', '0.02'], transport=_transport('B'))   # incomplete submission
