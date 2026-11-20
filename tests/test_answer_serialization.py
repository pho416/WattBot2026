"""Synthetic lossless schema conversions; no inference or gold labels."""
from wattbot.answer_serialization import (
    serialize_answer, serialize_runtime_answer, serialize_semantic_candidate_answer,
    serialize_proof_answer_value,
    serialize_explicit_boolean_answer,
)
from wattbot.contracts import Question


def test_explicit_boolean_serialization_preserves_verdict():
    question = Question('example', 'True or False: test assertion.', 'is_blank')
    original = {'submission': {'answer_value': 'False', 'ref_id': '["source"]'}}
    revised = serialize_answer(question, original)
    assert revised['submission']['answer_value'] == '0'
    assert original['submission']['answer_value'] == 'False'
    question = Question('example', 'Which label is False?', 'is_blank')
    assert serialize_answer(question, original) is original


def test_native_first_boolean_normalization_is_narrow_and_lossless():
    question = Question('example', 'True or False: test assertion.', 'is_blank')
    original = {'submission': {'id':'example', 'answer_value':'False', 'answer_unit':'is_blank',
        'ref_id':'["source"]', 'explanation':'verdict'}}
    normalized = serialize_explicit_boolean_answer(question, original)
    assert normalized['submission']['answer_value'] == '0'
    assert normalized['submission']['ref_id'] == original['submission']['ref_id']
    assert original['submission']['answer_value'] == 'False'
    original['submission']['answer_value'] = 'False or context'
    assert serialize_explicit_boolean_answer(question, original) is original
    categorical = Question('example', 'Which label is False?', 'is_blank')
    assert serialize_explicit_boolean_answer(categorical, original) is original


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


def test_candidate_keeps_frozen_variant_shortening_while_semantic_preserves_exact_model_name():
    question = Question('example',
        'For long prompts, which small non-reasoning model in the same family generation is referenced?',
        'is_blank')
    original = {'answer_type': 'categorical',
        'submission': {'answer_value': 'GPT-4.1 nano', 'answer_unit': 'is_blank',
                       'ref_id': '["source"]', 'explanation': 'Proof explanation.'},
        'facts': [{'doc_id': 'source', 'original_quote': 'GPT-4.1 nano'}]}
    # The submitted candidate's existing output remains unchanged by this task.
    assert serialize_runtime_answer(question, original)['submission']['answer_value'] == 'GPT-4.1'
    # The experimental B-only formatter preserves the exact proof-backed variant.
    assert serialize_runtime_answer(question, original,
        semantic_candidate=True)['submission']['answer_value'] == 'GPT-4.1 nano'


def test_semantic_serializer_preserves_unseen_entity_and_model_variants():
    question = Question('example', 'Which model variant is identified in the source?', 'is_blank')
    for value in ('Llama 3.1 8B Instruct', 'NVIDIA H100 SXM5 80GB', 'Claude 3.7 Sonnet'):
        original = {'answer_type': 'categorical',
            'submission': {'answer_value': value, 'answer_unit': 'is_blank',
                           'ref_id': '["source"]', 'explanation': 'Separate explanation.'},
            'facts': [{'doc_id': 'source', 'original_quote': value}]}
        assert serialize_semantic_candidate_answer(question, original)['submission']['answer_value'] == value


def test_semantic_serializer_compacts_only_a_unique_source_supported_question_phrase():
    question = Question('example',
        "A study evaluates three levers for cutting a workload's emissions: geographic region, time of day, and dynamic pausing. Which of the three do the authors say they are the first to address?",
        'is_blank')
    original = {'answer_type': 'categorical',
        'submission': {'answer_value': 'changing the time of day during which the model is run',
                       'answer_unit': 'is_blank', 'ref_id': '["source"]',
                       'explanation': 'The source supports the time-of-day lever.'},
        'facts': [{'doc_id': 'source',
                   'original_quote': 'changing the time of day during which the model is run'}]}
    revised = serialize_semantic_candidate_answer(question, original)
    assert revised['submission']['answer_value'] == 'time of day'
    assert revised['submission']['ref_id'] == original['submission']['ref_id']
    assert revised['submission']['explanation'] == original['submission']['explanation']

    unsupported = {'answer_type': 'categorical',
        'submission': {'answer_value': 'changing the time of day during which the model is run',
                       'answer_unit': 'is_blank', 'ref_id': '["source"]',
                       'explanation': 'time of day appears only in this explanation.'},
        'facts': [{'doc_id': 'source', 'original_quote': 'Changing when a workload is run.'}]}
    assert serialize_semantic_candidate_answer(question, unsupported) is unsupported


def test_proof_answer_value_preservation_skips_phrase_compression_and_keeps_citations():
    question = Question('q464',
        "A study evaluates three levers for cutting a workload's emissions: geographic region, time of day, and dynamic pausing. Which of the three do the authors say they are the first to address?",
        'is_blank')
    value = ('changing the time of day during which the model is run. While the former has been recognized by prior work '
             '[13, 23], we are the first to address the latter')
    original = {'answer_type': 'categorical', 'submission': {'answer_value': value,
        'answer_unit': 'is_blank', 'ref_id': '["dodge2022"]', 'explanation': 'proof'},
        'facts': [{'doc_id': 'dodge2022', 'original_quote': value}]}
    result = serialize_proof_answer_value(question, original)
    assert result['submission']['answer_value'] == value
    assert result['submission']['ref_id'] == original['submission']['ref_id']
    assert result['facts'] == original['facts']

    # The production runtime dispatcher selects the same isolated formatter.
    routed = serialize_runtime_answer(question, original,
        proof_answer_value_preservation=True)
    assert routed['submission']['answer_value'] == value
    assert routed['submission']['ref_id'] == original['submission']['ref_id']


def test_runtime_rejects_conflicting_semantic_and_proof_value_serializers():
    question = Question('example', 'Which source-backed lever?', 'is_blank')
    original = {'answer_type': 'categorical',
        'submission': {'answer_value': 'time of day', 'answer_unit': 'is_blank',
                       'ref_id': '["source"]'},
        'facts': [{'original_quote': 'time of day'}]}
    import pytest
    with pytest.raises(ValueError, match='Select one answer serialization mode'):
        serialize_runtime_answer(question, original, semantic_candidate=True,
            proof_answer_value_preservation=True)


def test_proof_answer_value_preservation_obeys_explicit_noun_limit_for_q508_shape():
    question = Question('q508',
        'Answer with a noun phrase of at most three words.', 'is_blank')
    original = {'answer_type': 'categorical', 'submission': {'answer_value': 'Power Distribution Unit (PDU) level',
        'answer_unit': 'is_blank', 'ref_id': '["mlperfpower2024"]', 'explanation': 'proof'},
        'facts': [{'doc_id': 'mlperfpower2024',
                   'original_quote': 'The power draw can be resolved to the Power Distribution Unit (PDU) level.'}]}
    result = serialize_proof_answer_value(question, original)
    assert result['submission']['answer_value'] == 'Power Distribution Unit'
    assert len(result['submission']['answer_value'].split()) == 3
    assert result['submission']['ref_id'] == original['submission']['ref_id']


def test_proof_answer_value_preservation_does_not_claim_relation_or_change_other_controls():
    cases = [
        ('q433', 'Which small non-reasoning model in the same family generation is cited?',
         'DeepSeek-V3', 'DeepSeek-V3'),
        ('q170', 'What does direct equipment cooling risk introducing?',
         'contaminants', 'contaminants'),
        ('q037', 'How many million gallons per day?', '3', '3'),
        ('q085', 'How many times the energy?', '53.625', '53.625'),
        ('q470', 'How many vans?', '19000', '19000'),
    ]
    for qid, text, value, expected in cases:
        question = Question(qid, text, 'is_blank')
        original = {'answer_type': 'categorical' if qid in {'q433', 'q170'} else 'scalar',
            'submission': {'answer_value': value, 'answer_unit': 'is_blank',
                           'ref_id': '["source"]', 'explanation': 'proof'},
            'facts': [{'doc_id': 'source', 'original_quote': value}]}
        assert serialize_proof_answer_value(question, original)['submission']['answer_value'] == expected
    boolean = Question('bool', 'True or False: X?', 'is_blank')
    original = {'answer_type': 'boolean', 'submission': {'answer_value': 'False',
        'answer_unit': 'is_blank', 'ref_id': '["source"]', 'explanation': 'proof'}}
    assert serialize_proof_answer_value(boolean, original)['submission']['answer_value'] == '0'


def test_proof_answer_value_preserves_numeric_qualifier_context():
    # The official numeric answer slot carries the boundary/value. The original
    # proof and source quote retain whether it is a bound, estimate, or interval.
    cases = [
        ('up to', '3', 'The source says use up to 3 units.'),
        ('at least', '3', 'The source says at least 3 units.'),
        ('more than', '3', 'The source says more than 3 units.'),
        ('approximately', '3', 'The source says approximately 3 units.'),
        ('exactly', '3', 'The source says exactly 3 units.'),
        ('interval', '[2,3]', 'The source reports an interval from 2 to 3 units.'),
    ]
    for qualifier, value, statement in cases:
        question = Question('example', f'How many units ({qualifier})?', 'units')
        original = {
            'answer_type': 'range' if qualifier == 'interval' else 'scalar',
            'submission': {'id': 'example', 'answer_value': value,
                'answer_unit': 'units', 'ref_id': '["source"]',
                'explanation': statement},
            'facts': [{'doc_id': 'source', 'original_quote': statement,
                'scope_rationale': statement}],
            'expression': {'fact': 'f1'},
        }
        serialized = serialize_proof_answer_value(question, original)
        assert serialized is original
        assert serialized['submission']['answer_value'] == value
        assert serialized['submission']['explanation'] == statement
        assert serialized['facts'] == original['facts']
