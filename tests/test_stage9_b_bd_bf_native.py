import json
from decimal import Decimal
from pathlib import Path

from repro.stage9_b_bd_bf_native import (
    ARMS, BYTE_LIMIT, MAX_OUTPUT, NEW_RUN_CAP, NEW_RUN_RESERVE,
    NEW_RUN_WORKING, OUTPUT_PRICE, INPUT_PRICE, PLANNER_OUTPUT,
)

ROOT = Path(__file__).resolve().parents[1]
RUN = ROOT / 'outputs/research/stage9_b_bd_bf_native/stage9_b_bd_bf_253cc83f_666bd47f'


def test_fresh_budgeted_cohort_is_frozen_and_disjoint_from_parent_and_stage9():
    child = json.loads((RUN / 'FRESH_COHORT_MANIFEST.json').read_text(encoding='utf-8'))
    parent = json.loads((ROOT / child['parent_pool']['path']).read_text(encoding='utf-8'))
    prior = json.loads((ROOT / 'outputs/research/stage9_native_ab/stage9_native_ab_20261122T021512Z_4e7622ab/FRESH_COHORT_MANIFEST.json').read_text(encoding='utf-8'))
    ids = child['question_ids']
    assert len(ids) == len(set(ids)) == 10
    assert set(ids).issubset(set(parent['question_ids']))
    assert not set(ids) & set(prior['selected_question_ids'])
    assert child['selection']['labels_accessed'] is False


def test_no_dedup_cost_ceiling_fits_run_working_and_user_caps():
    n = 10
    planner = ((Decimal(BYTE_LIMIT + 8192) * Decimal(INPUT_PRICE)) + PLANNER_OUTPUT * Decimal(OUTPUT_PRICE)) / Decimal(1_000_000)
    answer = ((Decimal(BYTE_LIMIT + 8192) * Decimal(INPUT_PRICE)) + MAX_OUTPUT * Decimal(OUTPUT_PRICE)) / Decimal(1_000_000)
    ceiling = n * planner + n * len(ARMS) * answer
    assert ceiling == Decimal('0.465571840')
    assert ceiling <= NEW_RUN_WORKING
    assert ceiling + NEW_RUN_RESERVE <= NEW_RUN_CAP


def test_local_preflight_uses_real_retrieval_and_keeps_baseline_in_d_and_f():
    preflight = json.loads((RUN / 'LOCAL_NATIVE_PREFLIGHT.json').read_text(encoding='utf-8'))
    assert preflight['passed'] is True
    assert preflight['real_local_dense_retrieval'] is True
    assert preflight['real_local_bm25_and_completion'] is True
    assert preflight['provider_calls'] == preflight['paid_inference'] == 0
    assert preflight['labels_read'] is False
    assert preflight['question_count'] == 10
    assert len(preflight['questions']) == 30
    assert preflight['all_baseline_nodes_preserved'] is True
    assert preflight['max_serialized_request_bytes'] < BYTE_LIMIT


def test_stage9_contract_and_serialized_system_are_identical_across_arms():
    preflight = json.loads((RUN / 'LOCAL_NATIVE_PREFLIGHT.json').read_text(encoding='utf-8'))
    rows = preflight['questions']
    assert len(rows) == 30
    assert preflight['all_baseline_nodes_preserved'] is True
    for qid in {row['question_id'] for row in rows}:
        items = [row for row in rows if row['question_id'] == qid]
        assert {row['arm'] for row in items} == {'B', 'BD', 'BF'}
        assert len({row['system_sha256'] for row in items}) == 1
