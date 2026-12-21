"""Hand-authored scientific source counterfactuals, independent of benchmark labels."""
from dataclasses import dataclass
import hashlib
from types import SimpleNamespace

from wattbot.contracts import Question
from wattbot.evidence.question_requirements import parse_requirement_response
from test_question_requirements import blank_response


@dataclass(frozen=True)
class RelationCase:
    name: str
    texts: tuple[str, ...]
    source_truth: bool | None
    deterministic_support: bool
    subject: str = 'Benchmark X'
    object: str = 'Model A'
    predicate: str = 'evaluates'
    scope: str | None = None
    ambiguous: bool = False

    def inputs(self):
        question = Question('synthetic_' + self.name,
            f'Does {self.subject} {self.predicate} {self.object}?' +
            (f' Restrict the claim to {self.scope}.' if self.scope else ''), 'is_blank')
        raw = blank_response(status='resolved')
        raw.update(answer_type='boolean', target={'kind': 'relationship',
            'description': 'Requested source-bound relationship', 'entity_id': None,
            'quantity_id': None, 'relation_id': 'relation'})
        raw['entities'] = [
            {'id': 'subject', 'mention': self.subject, 'role': 'model' if self.subject == 'U-net' else 'benchmark',
             'identity_status': 'ambiguous' if self.ambiguous else 'exact_mention',
             'candidate_mentions': ['Benchmark X version 1', 'Benchmark X version 2'] if self.ambiguous else []},
            {'id': 'object', 'mention': self.object, 'role': 'dataset' if self.object == 'LIDC' else 'model',
             'identity_status': 'exact_mention', 'candidate_mentions': []}]
        raw['relations'] = [{'id': 'relation', 'subject_entity_id': 'subject',
            'predicate': self.predicate, 'object_entity_id': 'object', 'required': True,
            'interpretation': 'resolved'}]
        if self.ambiguous:
            raw['interpretation_status'] = 'ambiguous'
            raw['uncertainty_notes'] = ['The source/model instance is ambiguous.']
        if self.scope:
            raw['scopes'] = [{'id': 'scope', 'dimension': 'study', 'question_quote': self.scope,
                             'entity_id': 'subject', 'required': True}]
            raw['dependencies'] = [{'id': 'scope_first', 'prerequisite_id': 'scope',
                                   'dependent_id': 'relation', 'rationale': 'Preserve study scope.'}]
        contract = parse_requirement_response(raw, question)
        rows = []
        documents = {}
        for index, text in enumerate(self.texts):
            doc = 'study-paper' if index == 0 else 'model-paper'
            source_hash = hashlib.sha256(('step5-source-' + doc).encode()).hexdigest()
            documents[doc] = {'source_sha256': source_hash}
            rows.append({'doc_id': doc, 'node_id': doc + ':s1:p1:s1', 'text': text, 'page': 1,
                         'metadata': {'document_id': doc, 'source_sha256': source_hash, 'page': 1}})
        native = {'evidence': rows, 'submission': {'id': question.id, 'answer_value': 'is_blank',
            'answer_unit': 'is_blank', 'ref_id': 'is_blank', 'explanation': 'Injected native insufficiency control.'},
            'status': 'abstain'}
        return question, contract, native, SimpleNamespace(documents=documents)


RELATION_CASES = (
    RelationCase('explicit', ('Benchmark X evaluates Model A.',), True, True),
    RelationCase('past', ('Benchmark X evaluated Model A.',), True, True),
    RelationCase('passive', ('Model A was evaluated on Benchmark X.',), True, True),
    RelationCase('auxiliary', ('Benchmark X does evaluate Model A.',), True, True),
    RelationCase('adverb', ('Benchmark X directly evaluates Model A.',), True, True),
    RelationCase('wrong_study', ('Benchmark Y evaluates Model A.',), False, False),
    RelationCase('wrong_model_same_value', ('Benchmark X evaluates Model B with 6 parameters.',), False, False),
    RelationCase('wrong_version', ('Benchmark X evaluates Model A version 2.',), False, False, object='Model A version 1'),
    RelationCase('reversed', ('Model A evaluates Benchmark X.',), False, False),
    RelationCase('negated', ('Benchmark X did not evaluate Model A.',), False, False),
    RelationCase('negated_subject', ('Not Benchmark X evaluates Model A.',), False, False),
    RelationCase('false_embedded_assertion', ('It is false that Benchmark X evaluates Model A.',), False, False),
    RelationCase('conditional', ('If Benchmark X evaluates Model A, the result will be published.',), False, False),
    RelationCase('question_in_source', ('Does Benchmark X evaluate Model A?',), False, False),
    RelationCase('third_party_attribution', ('Benchmark X reports Model B evaluates Model A.',), False, False),
    RelationCase('proposed', ('Benchmark X proposed to evaluate Model A.',), False, False),
    RelationCase('expected', ('Benchmark X was expected to evaluate Model A.',), False, False),
    RelationCase('aim', ('Benchmark X aims to evaluate Model A.',), False, False),
    RelationCase('modal', ('Benchmark X might evaluate Model A.',), False, False),
    RelationCase('unasserted_context', ('Without evidence that Benchmark X evaluates Model A.',), False, False),
    RelationCase('keyword_overlap', ('Benchmark X discusses Model A and evaluates a different model.',), False, False),
    RelationCase('contradiction', ('Benchmark X evaluates Model A.', 'Benchmark X never evaluates Model A.'), False, False),
    RelationCase('paraphrase_pending', ('Model A underwent evaluation in Benchmark X.',), True, True),
    RelationCase('ambiguous_alias', ('Benchmark X evaluates Model A.',), None, False, ambiguous=True),
    RelationCase('missing_source', ('A different experiment is discussed.',), False, False),
    RelationCase('scoped_dataset', ('In Study Alpha, U-net uses LIDC.',), True, True,
                 subject='U-net', object='LIDC', predicate='uses_dataset', scope='Study Alpha'),
    RelationCase('wrong_study_dataset', ('In Study Beta, U-net uses LIDC.',), False, False,
                 subject='U-net', object='LIDC', predicate='uses_dataset', scope='Study Alpha'),
    RelationCase('universal_unjustified', ('In Study Alpha, U-net uses LIDC.',), False, False,
                 subject='U-net', object='LIDC', predicate='uses_dataset', scope='every U-net study'),
)


NUMERIC_CASES = (
    ('explicit', 'Model A has 6 parameters.', True),
    ('magnitude', 'Model A has 6.1 billion parameters.', True),
    ('measurement_phrase', 'Model A has a parameter count of 6.', False),  # Missing source-adjacent unit.
    ('wrong_entity', 'Model B has 6 parameters.', False),
    ('other_entity_same_sentence', 'Model A discusses Model B which has 6 parameters.', False),
    ('negated', 'Model A does not have 6 parameters.', False),
    ('conditional', 'If Model A has 6 parameters, its size will be checked.', False),
    ('modal', 'Model A might have 6 parameters.', False),
    ('incompatible_unit', 'Model A has 6 kWh.', False),
)
