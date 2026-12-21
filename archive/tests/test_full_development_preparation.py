from repro.full_development_evaluation.prepare_offline import (
    build_freeze, is_boolean, stable_rank,
)


def test_freeze_is_deterministic_and_label_blind():
    a, inventory_a, table_a = build_freeze()
    b, inventory_b, table_b = build_freeze()
    assert a == b
    assert inventory_a == inventory_b
    assert table_a == table_b
    assert len(a['question_ids'] if 'question_ids' in a else a['selection']['selected_question_ids']) == 24
    assert a['labels_accessed'] is False
    assert a['protected_test_labels_accessed'] is False
    assert inventory_a['authorized_development_pool']['answer_and_reference_columns_loaded'] is False


def test_residual_pool_disjoint_and_metadata_strata_included():
    manifest, _, table_rows = build_freeze()
    selected = set(manifest['selection']['selected_question_ids'])
    assert len(selected) == 24
    assert not selected.intersection(manifest['exposure_subtraction']['latest_run_ids'])
    assert not selected.intersection(manifest['eligibility_source']['stage9_scored_ids'])
    assert all(r['id'] in selected for r in manifest['questions'] if r['selection_stratum'] == 'boolean')
    assert all(r['id'] in selected for r in manifest['questions'] if r['Table'].strip() in {'1','true','True'})
    assert len(table_rows) == 31


def test_boolean_typing_requires_explicit_boolean_question():
    assert is_boolean({'answer_unit':'is_blank','question':'True or False: sample claim?'})
    assert not is_boolean({'answer_unit':'is_blank','question':'Name the scientific concept.'})
    assert stable_rank('seed','q123') == stable_rank('seed','q123')
