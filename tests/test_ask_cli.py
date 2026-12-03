"""Offline tests for the `wattbot ask` wrapper. No network, no API, no models."""
import json
from decimal import Decimal
from pathlib import Path

import pytest

from wattbot import ask


def ns(**kw):
    base = dict(check=False, question=None, unit=None, id=None, ids=None, file=None, all=False, out=None, budget_usd=None,
                visual='auto', dry_run=False, yes_spend=False, resume=False, json=False)
    base.update(kw)
    return type('A', (), base)()


@pytest.fixture
def root(tmp_path):
    (tmp_path / 'data/raw').mkdir(parents=True)
    (tmp_path / 'data/raw/test_Q.csv').write_text('id,question,answer_unit\nq001,What is X?,kWh\nq002,Is Y true?,is_blank\n', encoding='utf-8')
    return tmp_path


def test_exactly_one_selector(root):
    with pytest.raises(ask.UserError):
        ask.resolve_questions(ns(), root)
    with pytest.raises(ask.UserError):
        ask.resolve_questions(ns(question='a', id='q001'), root)


def test_adhoc_question_and_unit(root):
    rows = ask.resolve_questions(ns(question='  How much?  ', unit='kWh'), root)
    assert rows == [{'id': 'adhoc-001', 'question': 'How much?', 'answer_unit': 'kWh'}]
    assert ask.resolve_questions(ns(question='q'), root)[0]['answer_unit'] == 'is_blank'


def test_empty_and_overlong_question_rejected(root):
    for bad in ('   ', 'x' * (ask.MAX_QUESTION_CHARS + 1)):
        with pytest.raises(ask.UserError):
            ask.resolve_questions(ns(question=bad), root)


def test_dataset_ids(root):
    rows = ask.resolve_questions(ns(ids='q001, q002'), root)
    assert [r['id'] for r in rows] == ['q001', 'q002'] and rows[0]['answer_unit'] == 'kWh'
    assert len(ask.resolve_questions(ns(all=True), root)) == 2
    with pytest.raises(ask.UserError, match='unknown'):
        ask.resolve_questions(ns(id='q999'), root)
    with pytest.raises(ask.UserError, match='duplicate'):
        ask.resolve_questions(ns(ids='q001,q001'), root)


def test_missing_dataset_is_a_clear_error(tmp_path):
    with pytest.raises(ask.UserError, match='test_Q.csv'):
        ask.resolve_questions(ns(id='q001'), tmp_path)


def test_csv_and_json_files(tmp_path, root):
    c = tmp_path / 'q.csv'
    c.write_text('question,answer_unit\nA?,kWh\nB?,\n', encoding='utf-8')
    rows = ask.resolve_questions(ns(file=str(c)), root)
    assert [r['id'] for r in rows] == ['file-001', 'file-002'] and rows[1]['answer_unit'] == 'is_blank'
    j = tmp_path / 'q.json'
    j.write_text(json.dumps({'questions': ['plain string?', {'id': 'mine', 'question': 'obj?', 'answer_unit': 'MWh'}]}))
    rows = ask.resolve_questions(ns(file=str(j)), root)
    assert rows[1] == {'id': 'mine', 'question': 'obj?', 'answer_unit': 'MWh'}
    bad = tmp_path / 'bad.csv'
    bad.write_text('foo\n1\n')
    with pytest.raises(ask.UserError, match='question'):
        ask.resolve_questions(ns(file=str(bad)), root)
    with pytest.raises(ask.UserError, match='not found'):
        ask.resolve_questions(ns(file=str(tmp_path / 'nope.csv')), root)
    broken = tmp_path / 'broken.json'
    broken.write_text('{')
    with pytest.raises(ask.UserError, match='invalid JSON'):
        ask.resolve_questions(ns(file=str(broken)), root)


def test_invalid_ids_rejected():
    for bad in ('', 'a b', 'a/b', 'a,b'):
        with pytest.raises(ask.UserError):
            ask._validate_row({'id': bad, 'question': 'q'})


@pytest.mark.parametrize('bad', ['abc', '0', '-1', 'nan', 'inf'])
def test_budget_validation(bad):
    with pytest.raises(ask.UserError):
        ask.parse_budget(bad)
    assert ask.parse_budget('0.05') == Decimal('0.05')


def test_budget_cap_never_exceeds_budget_plus_one_reservation():
    assert ask.plan_budget([], Decimal('0.10')) == Decimal('0.10') + ask.MAX_RESERVATION


def test_prepare_inputs_has_no_visual_receipts(tmp_path):
    rows = [{'id': 'q1', 'question': 'Q?', 'answer_unit': 'kWh'}]
    p = ask.prepare_inputs(rows, tmp_path)['q1']
    data = json.loads(p.read_text())
    assert data['rows'] == rows and data['visual_receipts_by_q'] == {'q1': {}}


def test_command_targets_production_profile_and_visual_flag(tmp_path):
    cmd = ask.build_command(tmp_path / 'i.json', tmp_path, Decimal('0.1'), 'off', python='py')
    assert cmd[:6] == ['py', '-m', 'wattbot', 'cp', 'run', '--profile'] and cmd[6] == 'candidate_v2'
    assert cmd[cmd.index('--visual') + 1] == 'off' and '--i-authorize-paid-calls' in cmd


def test_run_requires_budget_and_spend_flag(root, monkeypatch):
    monkeypatch.setattr(ask, 'check_assets', lambda *a, **k: [])
    out = root / 'o'
    with pytest.raises(ask.UserError, match='budget'):
        ask.run(ns(question='q', out=str(out), visual='off', dry_run=True), root)
    with pytest.raises(ask.UserError, match='yes-spend'):
        ask.run(ns(question='q', out=str(out), visual='off', budget_usd='0.05'), root)


def test_dry_run_makes_no_calls_and_reports_missing_assets(root, monkeypatch, capsys):
    def boom(*a, **k):
        raise AssertionError('subprocess must not run in dry-run')
    monkeypatch.setattr(ask.subprocess, 'run', boom)
    rc = ask.run(ns(ids='q001,q002', out=str(root / 'o'), visual='off', budget_usd='0.05', dry_run=True), root)
    text = capsys.readouterr().out
    assert rc == 0 and 'TEXT-ONLY' in text and 'dry run: no API calls made' in text and 'missing' in text
    assert (root / 'o/inputs/IN_q001.json').is_file()


def test_live_run_refuses_when_assets_missing_and_suggests_text_only(root):
    with pytest.raises(ask.UserError, match='cannot run'):
        ask.run(ns(question='q', out=str(root / 'o'), budget_usd='0.05', yes_spend=True, visual='off'), root)


def test_multimodal_without_runtime_is_refused_not_downgraded(root, monkeypatch):
    monkeypatch.setattr(ask, 'check_assets', lambda *a, **k: [])
    monkeypatch.setattr(ask, 'visual_runtime_problems', lambda: ['no NVIDIA GPU visible (nvidia-smi)'])
    with pytest.raises(ask.UserError, match='--visual off'):
        ask.run(ns(question='q', out=str(root / 'o'), budget_usd='0.05', yes_spend=True), root)


def test_missing_key_is_clear(root, monkeypatch):
    monkeypatch.setattr(ask, 'check_assets', lambda *a, **k: [])
    monkeypatch.setattr(ask, 'api_key', lambda: None)
    with pytest.raises(ask.UserError, match='OPENROUTER_API_KEY'):
        ask.run(ns(question='q', out=str(root / 'o'), budget_usd='0.05', yes_spend=True, visual='off'), root)


def test_existing_run_dir_requires_resume(root):
    (root / 'o/run').mkdir(parents=True)
    with pytest.raises(ask.UserError, match='resume'):
        ask.run(ns(question='q', out=str(root / 'o'), budget_usd='0.05', visual='off', dry_run=True), root)


def test_visual_status_never_claims_visual_when_off_or_fallback():
    rec = {'receipt': {'pipe': {'rafr_visual': {'status': 'fallback', 'reason': 'gpu_unavailable'}}}}
    assert 'text-only' in ask.visual_status(rec, 'off')
    assert ask.visual_status(rec, 'auto').startswith('NOT USED')
    used = {'receipt': {'rafr_visual': {'status': 'enriched', 'selected_figure': 'fig3'}}}
    assert ask.visual_status(used, 'auto') == 'figure evidence used'


def test_format_record_shows_answer_unit_refs_explanation():
    rec = {'prediction': {'answer_value': '42', 'answer_unit': 'kWh', 'ref_id': ['a2023', 'b2024'], 'explanation': 'because'}, 'receipt': {}}
    q = {'id': 'q1', 'question': 'How much?', 'answer_unit': 'kWh'}
    text = ask.format_record(rec, q, {'a2023': {'title': 'Paper A'}}, 'off')
    for needle in ('answer      : 42', 'unit        : kWh', 'a2023 - Paper A', 'b2024', 'because', 'text-only'):
        assert needle in text


def test_ref_id_string_form_is_parsed():
    rec = {'prediction': {'answer_value': '1', 'ref_id': "['x1', 'y2']", 'explanation': ''}, 'receipt': {}}
    assert 'reference   : x1' in ask.format_record(rec, {'id': 'q', 'question': 'q', 'answer_unit': 'u'}, None, 'off')


def test_read_records_roundtrip_and_finish_writes_answers(tmp_path):
    (tmp_path / 'run').mkdir()
    rec = {'question_id': 'q1', 'prediction': {'answer_value': '7', 'answer_unit': 'x', 'ref_id': 'r1', 'explanation': 'e'}, 'receipt': {}}
    (tmp_path / 'run/mock_predictions.jsonl').write_text(json.dumps(rec) + '\n')
    rows = [{'id': 'q1', 'question': 'Q', 'answer_unit': 'x'}, {'id': 'q2', 'question': 'Q2', 'answer_unit': 'x'}]
    rc = ask.finish(rows, ask.read_records(tmp_path), tmp_path, 'off', tmp_path, False)
    assert rc == 1   # q2 unanswered -> non-zero
    data = json.loads((tmp_path / 'answers.json').read_text())
    assert data[0]['answer_value'] == '7' and 'text-only' in data[0]['visual']


def test_main_maps_user_errors_to_exit_code_2(capsys):
    assert ask.main(['--question', 'x']) == 2          # no budget
    assert 'error:' in capsys.readouterr().err


def test_cli_dispatches_ask_before_argparse(monkeypatch):
    from wattbot import cli
    called = {}
    monkeypatch.setattr(ask, 'main', lambda argv: called.setdefault('argv', argv) and 0)
    with pytest.raises(SystemExit):
        cli.main(['ask', '--check'])
    assert called['argv'] == ['--check']
