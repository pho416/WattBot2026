"""Offline orchestration contract tests; injected results are test fixtures only."""
import asyncio
import copy
from pathlib import Path
from types import SimpleNamespace

from wattbot.generation.api_budget import ModelLimit
from wattbot.contracts import Question
from wattbot.native.kohaku_production import KohakuWattBot


class OfflineBudget:
    def __init__(self):
        self.calls = []

    def begin(self, _question_id):
        self.calls = []


class AdapterSpy:
    def __init__(self):
        self.calls = []
        self.begin_count = 0

    def begin_question(self, _question_id):
        self.begin_count += 1


def bot_fixture(*, optional, planner=None, assessor=None):
    bot = KohakuWattBot.__new__(KohakuWattBot)
    bot._answer_lock = asyncio.Lock()
    bot.root = Path('.')
    bot.reference = Path('.')
    bot.index = Path('.')
    bot.budget = OfflineBudget()
    bot.limits = ModelLimit('offline/model', '0.1', '0.1', 4096)
    bot.native_budget = OfflineBudget()
    bot.head = 'source_bound_scientific'
    bot.scientific_tag = 'test_scientific'
    bot.module = None
    bot.pipeline = None
    bot.question_requirement_planning = optional
    bot.requirement_planner = planner
    bot.last_question_requirements = None
    bot.semantic_evidence_chains_enabled = optional
    bot.semantic_proof_integration_enabled = False
    bot.optional_semantic_recovery_enabled = optional
    bot.evidence_gap_recovery_enabled = optional
    bot.semantic_relation_assessor = assessor
    bot.step1_native_query_expansion_enabled = False
    bot.evidence_selection = False
    bot.source_span_selection = True
    bot.evidence_ordering = False
    bot.question_page_recovery = True
    bot.scope_operand_selection = False
    bot.operand_query_fallback = True
    bot.source_operand_verification = True
    bot.table_geometry_adapter = True
    bot.diagnostics = None
    bot._table_cache = {}
    bot.corpus = SimpleNamespace(documents={})
    bot.last_semantic_evidence_coverage = None
    bot.last_kohaku_evidence = ()
    bot.last_evidence_gap_recovery_report = None
    bot.last_semantic_proof_receipt = None
    return bot


def test_accepted_candidate_baseline_answer_skips_optional_semantic_operations(monkeypatch):
    from wattbot.native import kohaku_live

    planner, assessor = AdapterSpy(), AdapterSpy()
    bot = bot_fixture(optional=True, planner=planner, assessor=assessor)
    question = Question('q_test', 'Which quantity is reported?', 'units')
    native = {'id': question.id, 'status': 'answer', 'submission': {
        'id': question.id, 'answer_value': '7', 'answer_unit': question.answer_unit,
        'ref_id': '["source"]', 'explanation': 'Native baseline answer.'}, 'evidence': [],
        'mock_inference': False}
    events = []
    monkeypatch.setattr(kohaku_live, 'pipeline', lambda *_args: (object(), object()))

    async def answer(_module, _pipeline, _question):
        events.append('baseline_native')
        return copy.deepcopy(native)

    monkeypatch.setattr(kohaku_live, 'answer', answer)

    async def refine(_question, original):
        events.append('baseline_proof')
        return ({'id': question.id, 'status': 'answer', 'answer_type': 'scalar',
            'submission': copy.deepcopy(native['submission']), 'verification': 'source_verified',
            'facts': [], 'proof_attempts': []}, [])

    bot.refine_native = refine
    result = asyncio.run(bot.answer(question))
    assert events == ['baseline_native', 'baseline_proof']
    assert planner.begin_count == assessor.begin_count == 1
    assert planner.calls == assessor.calls == []
    assert result['submission'] == native['submission']
    assert 'optional_semantic_recovery' not in result
    assert 'semantic_runtime' not in result


def test_semantic_candidate_initial_contract_matches_submitted_candidate():
    from wattbot.native.submission_run import canonical_profile

    root = Path(__file__).resolve().parents[1]
    _, candidate_profile, _ = canonical_profile(root, 'candidate')
    _, semantic, _ = canonical_profile(root, 'semantic_candidate')
    for key in ('primary_backbone', 'answer_head', 'model', 'provider', 'temperature',
                'reasoning_enabled', 'limits', 'native_max_output_tokens',
                'native_attempts', 'proof_attempts', 'features', 'evidence_ordering'):
        assert semantic[key] == candidate_profile[key]
    assert semantic['primary_backbone'] == 'kohaku_source_native'
    assert not candidate_profile.get('optional_semantic_recovery_enabled', False)
    assert semantic['optional_semantic_recovery_enabled'] is True
    assert semantic['semantic_proof_integration_enabled'] is False
    assert semantic['step1_native_query_expansion_enabled'] is False


def test_recovery_trigger_distinguishes_missing_evidence_from_scope_conflict():
    recoverable = {'status': 'abstain', 'submission': {
        'explanation': 'Insufficient source evidence for the requested measurement.'}}
    conflict = {'status': 'abstain', 'submission': {
        'explanation': 'The requested values use incompatible scope and are not comparable.'}}
    unspecified = {'status': 'abstain', 'submission': {'explanation': 'Unable to answer.'}}
    assert KohakuWattBot._baseline_failure_is_recoverable(recoverable)
    assert not KohakuWattBot._baseline_failure_is_recoverable(conflict)
    assert not KohakuWattBot._baseline_failure_is_recoverable(unspecified)


def test_structured_table_gap_is_recoverable_but_other_proof_failures_are_not():
    from types import SimpleNamespace

    candidate_answer = {'status': 'answer', 'submission': {
        'answer_value': '53.6', 'explanation': 'Candidate produced a value.'}}
    table_gap = SimpleNamespace(failure_stage='source_bound_proof_unresolved', proof_attempts=[{
        'issues': ['Source-bound operand verification: Unresolved table column: '
                   'flat row/header unit association requires original structured evidence']}])
    assert KohakuWattBot._baseline_failure_is_recoverable(candidate_answer, table_gap)

    for issue in (
        'Output dimensions disagree with requested unit',
        'Invalid structured table cell reference',
        'Unresolved operand f1: ambiguous required roles',
        'Source quote absent or ambiguous; no inferred coordinates',
    ):
        proof_failure = SimpleNamespace(failure_stage='source_bound_proof_unresolved',
            proof_attempts=[{'issues': [issue]}])
        assert not KohakuWattBot._baseline_failure_is_recoverable(candidate_answer, proof_failure)

    assert not KohakuWattBot._baseline_failure_is_recoverable(candidate_answer,
        SimpleNamespace(failure_stage='source_bound_proof_unresolved', proof_attempts=[]))


def test_optional_recovery_allows_one_retry_and_keeps_baseline_abstention_on_failure(monkeypatch):
    from wattbot.evidence import chains as evidence_chains

    planner, assessor = AdapterSpy(), AdapterSpy()
    bot = bot_fixture(optional=True, planner=planner, assessor=assessor)
    question = Question('q_test', 'Which quantity is reported?', 'units')
    native = {'id': question.id, 'status': 'abstain', 'submission': {
        'id': question.id, 'answer_value': 'is_blank', 'answer_unit': 'is_blank',
        'ref_id': 'is_blank', 'explanation': 'Insufficient source evidence.'}, 'evidence': []}
    baseline = {'id': question.id, 'status': 'abstain', 'submission': native['submission'],
        'verification': 'unresolved_source_bound_proof'}
    coverage = SimpleNamespace(requirements=())
    report = SimpleNamespace(recovered_evidence=(SimpleNamespace(
        packet=SimpleNamespace(id='source:recovered')),), execution_status=SimpleNamespace(value='SUCCESS'),
        stop_reason='SOURCE_COVERAGE_PROGRESS')
    monkeypatch.setattr(evidence_chains, 'serialize_coverage_diagnostics', lambda _coverage: {'offline': True})
    bot.plan_question_requirements = lambda _question: asyncio.sleep(0, result=object())

    async def page_search(_question, _native):
        return {'selected_ids': []}

    async def assessment(_question, _native, _requirements):
        return coverage

    async def recovery(_question, _requirements, _native, _coverage):
        return report

    bot._search_question_pages_before_assessment = page_search
    bot.assess_semantic_evidence = assessment
    bot.recover_evidence_gaps = recovery
    calls = []

    async def retry(_question, _native, **kwargs):
        calls.append(kwargs)
        return ({'id': question.id, 'status': 'abstain', 'submission': baseline['submission']},
                [{'number': 3, 'actual_dollars': '0'}])

    bot.refine_native = retry
    result, trace, proof_calls = asyncio.run(bot._optional_recovery_after_abstention(
        question, native, baseline, baseline_calls=[{'number': 1}, {'number': 2}]))
    assert result is baseline
    assert trace['retry_status'] == 'RETRY_NOT_ACCEPTED'
    assert trace['new_evidence_ids'] == ['source:recovered']
    assert len(calls) == 1 and calls[0]['max_attempts'] == 1
    assert calls[0]['call_offset'] == 2
    assert calls[0]['extra_evidence'] == report.recovered_evidence
    assert len(proof_calls) == 3
