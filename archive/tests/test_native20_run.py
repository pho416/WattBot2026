"""Focused checks for the native20 run freeze (offline; no provider calls)."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
RUNS = sorted((ROOT / 'outputs/research/native20_eval').glob('native20_*'))
pytestmark = pytest.mark.skipif(not RUNS, reason='native20 run not frozen')


def read(p):
    return json.loads(Path(p).read_text(encoding='utf-8-sig'))


def test_bounded_caps_accepted_by_run_budget_rule():
    from wattbot.generation.run_budget import bounded_caps_valid
    run = RUNS[-1]
    auth, protocol = read(run / 'authorization.json'), read(run / 'protocol.json')
    assert bounded_caps_valid(auth, protocol['forecast'])
    assert auth['hard_cap'] == '0.20' and auth['working_cap'] == '0.15' and auth['maximum_actual_spend_usd'] == '0.20'


def test_cohorts_and_configs_match_frozen_manifest():
    run = RUNS[-1]
    m = read(run / 'FROZEN_QUESTION_MANIFEST.json')
    src = read(ROOT / m['source_manifest'].replace('\\', '/'))
    assert m['diagnostic_question_ids'] == [d['question_id'] for d in src['diagnostic']]
    assert m['untouched_question_ids'] == [u['question_id'] for u in src['untouched']]
    assert list(m['configurations']) == ['BD_C2', 'BD_C2_V', 'BD_C2_F_V'] and len(m['question_ids']) == 20


def test_prior_reuse_index_contains_diagnostic_bd_c2_requests():
    from repro.native20.run20 import _prev_reuse
    _, prev = _prev_reuse()
    src = read(ROOT / read(RUNS[-1] / 'FROZEN_QUESTION_MANIFEST.json')['source_manifest'].replace('\\', '/'))
    for d in src['diagnostic']:
        assert set(d['already_answered_in_native_run']) <= set(prev[d['question_id']])
