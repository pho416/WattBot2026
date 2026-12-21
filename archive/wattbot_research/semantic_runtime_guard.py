"""Opt-in guard for semantic candidate STEP 01 contracts."""


class UnactionableRequirements(BaseException):
    """Abort canonical execution before retrieval when STEP 01 is unsafe."""


def requirement_is_actionable(contract):
    return (contract is not None and contract.runtime_status == 'model_response' and
        contract.interpretation_status in {'resolved', 'partially_resolved'} and
        bool(contract.facts or contract.relations or contract.numerical_requirements or
             contract.operations or contract.comparisons or contract.scopes or
             contract.table_requirements or contract.source_roles))


class GuardedPlanner:
    """Wrap the production planner without replacing its typed contract."""

    def __init__(self, planner):
        self.planner = planner
        # KohakuWattBot initializes question scope through this completion.
        self.complete = planner.complete

    def plan(self, *args, **kwargs):
        contract = self.planner.plan(*args, **kwargs)
        if not requirement_is_actionable(contract):
            raise UnactionableRequirements('STEP01_NOT_ACTIONABLE; downstream stages stopped')
        return contract


def guard_adapters(builder):
    def build(*args, **kwargs):
        planner, assessor = builder(*args, **kwargs)
        return GuardedPlanner(planner), assessor
    return build
