from types import SimpleNamespace

import pytest

from wattbot_research.semantic_runtime_guard import GuardedPlanner, UnactionableRequirements, requirement_is_actionable


def contract(status='partially_resolved', runtime='model_response', **groups):
    values = dict(facts=(), relations=(), numerical_requirements=(), operations=(),
                  comparisons=(), scopes=(), table_requirements=(), source_roles=())
    values.update(groups)
    return SimpleNamespace(runtime_status=runtime, interpretation_status=status, **values)


def test_guard_accepts_actionable_partial_without_relabeling_status():
    value = contract(numerical_requirements=(object(),))
    inner = SimpleNamespace(complete=object(), plan=lambda *a, **k: value)
    guarded = GuardedPlanner(inner)
    assert guarded.plan(None).interpretation_status == 'partially_resolved'
    assert guarded.complete is inner.complete


def test_guard_accepts_resolved_actionable_contract():
    value = contract('resolved', facts=(object(),))
    inner = SimpleNamespace(complete=object(), plan=lambda *a, **k: value)
    guarded = GuardedPlanner(inner)
    assert guarded.plan(None) is value
    assert guarded.plan(None).interpretation_status == 'resolved'


@pytest.mark.parametrize('value', [contract('unresolved', numerical_requirements=(object(),)),
                                    contract('ambiguous', facts=(object(),)),
                                    contract('resolved', runtime='unresolved_fallback', facts=(object(),)),
                                    contract('resolved')])
def test_guard_rejects_unsupported_or_empty_step01_contract(value):
    assert not requirement_is_actionable(value)
    inner = SimpleNamespace(complete=object(), plan=lambda *a, **k: value)
    with pytest.raises(UnactionableRequirements):
        GuardedPlanner(inner).plan(None)


def test_guard_builder_preserves_real_assessor_adapter():
    from wattbot_research.semantic_runtime_guard import guard_adapters
    planner = SimpleNamespace(complete=object(), plan=lambda *a, **k: contract(facts=(object(),)))
    assessor = object()
    guarded, returned = guard_adapters(lambda *a, **k: (planner, assessor))()
    assert isinstance(guarded, GuardedPlanner)
    assert returned is assessor
