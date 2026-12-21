"""Synthetic categorical scope guard tests, without question-specific rules."""
from wattbot.grounding.scientific_policy import preserve_categorical_scope


def test_source_supported_native_term_not_expanded():
    native = {'status': 'answer', 'submission': {'answer_value': 'sleep', 'ref_id': '["paper"]'}}
    revised = {'answer_type': 'categorical', 'submission': {'answer_value': 'sleep and wake periods'},
               'facts': [{'doc_id': 'paper', 'original_quote': 'Mean covers sleep and wake periods.'}]}
    guarded = preserve_categorical_scope(revised, native)
    assert guarded['submission'] == native['submission']
    assert guarded['verification'] == 'native_categorical_scope_fallback'
    assert revised['submission']['answer_value'] == 'sleep and wake periods'


def test_distinct_or_unsupported_native_term_can_be_corrected():
    native = {'status': 'answer', 'submission': {'answer_value': 'active', 'ref_id': '["paper"]'}}
    revised = {'answer_type': 'categorical', 'submission': {'answer_value': 'sleep'},
               'facts': [{'doc_id': 'paper', 'original_quote': 'It captures sleep.'}]}
    assert preserve_categorical_scope(revised, native) is revised
    revised['submission']['answer_value'] = 'active and sleep'
    assert preserve_categorical_scope(revised, native) is revised


def test_numeric_outputs_and_other_source_do_not_trigger_guard():
    native = {'status': 'answer', 'submission': {'answer_value': 'sleep', 'ref_id': '["paper"]'}}
    revised = {'answer_type': 'categorical', 'submission': {'answer_value': 'sleep and wake'},
               'facts': [{'doc_id': 'different', 'original_quote': 'sleep and wake'}]}
    assert preserve_categorical_scope(revised, native) is revised
    revised['facts'][0]['doc_id'] = 'paper'
    revised['answer_type'] = 'scalar'
    assert preserve_categorical_scope(revised, native) is revised
