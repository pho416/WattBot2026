"""Guarded planner compatibility without inference."""
import pytest
from wattbot_research.cp_planner import apply_guarded_planner_repair, validate_repaired_query
from wattbot.evidence.post_packer.guarded_planner import apply_guarded_planner_repair as historical


@pytest.mark.parametrize('queries,candidates', [(['synthetic entity energy'], None), (['How do Alpha and Beta compare?'], None), (['How do Alpha and Beta compare?'], ['Alpha energy 9999', 'Alpha Beta energy']), ([], None)])
def test_guarded_planner_matches_historical(queries, candidates):
    args = dict(qid='synthetic', question='How do Alpha and Beta compare?', answer_unit='units', p0_queries=queries, candidate_repaired_queries=candidates)
    assert apply_guarded_planner_repair(**args) == historical(**args)


def test_rejects_unanchored_numbers():
    assert validate_repaired_query('Alpha 27 units', 'How much for Alpha?')[0] is False


def test_p0_dispatch_and_guarded_repair_are_connected():
    from wattbot_research.cp_planner import resolve_cp_planner
    seen=[]
    def dispatch(body):
        seen.append(body)
        return {'choices':[{'message':{'content':'["Alpha energy usage"]'},'finish_reason':'stop'}]}
    queries,receipt=resolve_cp_planner(qid='synthetic',question='What is Alpha energy?',answer_unit='units',model_id='test/model',dispatch=dispatch)
    assert queries==['Alpha energy usage'] and not receipt['repair']['repair_triggered']
    assert seen[0]['max_tokens']==256 and 'reasoning' not in seen[0]


def test_planner_dispatch_errors_propagate():
    from wattbot_research.cp_planner import resolve_cp_planner
    def dispatch(_): raise RuntimeError('budget failure')
    with pytest.raises(RuntimeError,match='budget failure'):
        resolve_cp_planner(qid='synthetic',question='Question?',answer_unit='',model_id='test/model',dispatch=dispatch)
