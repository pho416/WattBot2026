"""Synthetic lossless schema conversions; no inference or gold labels."""
from wattbot.answer_serialization import serialize_answer
from wattbot.contracts import Question


def test_explicit_boolean_serialization_preserves_verdict():
    question = Question('example', 'True or False: test assertion.', 'is_blank')
    original = {'submission': {'answer_value': 'False', 'ref_id': '["source"]'}}
    revised = serialize_answer(question, original)
    assert revised['submission']['answer_value'] == '0'
    assert original['submission']['answer_value'] == 'False'
    question = Question('example', 'Which label is False?', 'is_blank')
    assert serialize_answer(question, original) is original


def test_predicate_omits_only_question_named_object():
    question = Question('example', 'What ultimately happened to its originally proposed project?', 'is_blank')
    original = {'answer_type': 'categorical', 'submission': {'answer_value': 'scaled back its originally proposed project', 'ref_id': '["source"]'},
                'facts': [{'original_quote': 'The company scaled back its originally proposed project.'}]}
    assert serialize_answer(question, original)['submission']['answer_value'] == 'scaled back'
    original['facts'][0]['original_quote'] = 'The company scaled back its\n originally proposed project.'
    assert serialize_answer(question, original)['submission']['answer_value'] == 'scaled back'
    question = Question('example', 'What is it considering doing to its originally proposed project?', 'is_blank')
    original['submission']['answer_value'] = 'considering reducing the scale of its originally proposed project'
    original['facts'][0]['original_quote'] = 'The company is considering reducing the scale of its originally proposed project.'
    assert serialize_answer(question, original)['submission']['answer_value'] == 'reducing the scale'
    original['submission']['answer_value'] = 'not expanding its originally proposed project'
    original['facts'][0]['original_quote'] = original['submission']['answer_value']
    assert serialize_answer(question, original)['submission']['answer_value'] == 'not expanding'
    original['submission']['answer_value'] = 'reducing the scale of its planned project'
    original['facts'][0]['original_quote'] = original['submission']['answer_value']
    assert serialize_answer(question, original) is original


def test_single_entity_identifier_separates_scope_from_final_answer():
    question = Question('example', 'At low rate, which accelerator is underutilized?', 'is_blank')
    original = {'answer_type': 'categorical', 'submission': {'answer_value': 'at 2-3 req/s, M200 is underutilized', 'ref_id': '["source"]'},
                'facts': [{'original_quote': 'The report says at 2-3 req/s, M200 is underutilized.'}]}
    revised = serialize_answer(question, original)
    assert revised['submission']['answer_value'] == 'M200'
    assert revised['facts'] == original['facts'] and revised['submission']['ref_id'] == '["source"]'
    original['submission']['answer_value'] = 'M200 and M300 are underutilized'
    original['facts'][0]['original_quote'] = original['submission']['answer_value']
    assert serialize_answer(question, original) is original
    original['submission']['answer_value'] = 'M200 is underutilized'
    original['facts'] = []
    assert serialize_answer(question, original) is original


def test_noun_phrase_canonical_alias_requires_original_term():
    question = Question('example', 'Answer with a noun phrase of at most three words.', 'is_blank')
    original = {'submission': {'answer_value': 'Dynamic Task Unit (DTU) level'},
                'facts': [{'original_quote': 'Measurements at the Dynamic Task Unit (DTU) level.'}]}
    assert serialize_answer(question, original)['submission']['answer_value'] == 'Dynamic Task Unit'
    original['facts'] = []
    assert serialize_answer(question, original) is original
    original['facts'] = [{'original_quote': 'Measurements at the Dynamic Task Unit (OTHER) level.'}]
    original['submission']['answer_value'] = 'Dynamic Task Unit (OTHER) level'
    assert serialize_answer(question, original) is original
