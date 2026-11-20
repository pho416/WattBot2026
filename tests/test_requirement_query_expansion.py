import asyncio
from dataclasses import replace

from wattbot.contracts import Question
from wattbot.question_requirements import parse_requirement_response
from wattbot.requirement_query_expansion import (
    RequirementAwareQueryPlanner, supplementary_requirement_queries,
)
from test_question_requirements import blank_response


def partial_comparison(*, second_identity="exact_mention"):
    question = Question("q_query_expansion",
        "What is the ratio of parameter count for Model A to Model B?", "ratio")
    raw = blank_response(status="partially_resolved")
    raw.update(answer_type="comparison")
    raw["uncertainty_notes"] = ["One requested identity remains unresolved."]
    raw["entities"] = [
        {"id": "e_a", "mention": "Model A", "role": "model", "identity_status": "exact_mention", "candidate_mentions": []},
        {"id": "e_b", "mention": "Model B", "role": "model", "identity_status": second_identity,
         "candidate_mentions": ["Model B alias"] if second_identity != "exact_mention" else []},
    ]
    raw["numerical_requirements"] = [
        {"id": "n_a", "about_entity_id": "e_a", "measure": "parameter count", "role": "operand",
         "requested_unit": "", "input_unit_candidates": ["parameters"], "unit_dimension": "count", "required": True},
        {"id": "n_b", "about_entity_id": "e_b", "measure": "parameter count", "role": "operand",
         "requested_unit": "", "input_unit_candidates": ["parameters"], "unit_dimension": "count", "required": True},
    ]
    raw["operations"] = [{"id": "op_ratio", "operator": "ratio",
        "operand_ids": ["n_a", "n_b"], "output_requirement_id": None}]
    return question, parse_requirement_response(raw, question)


def test_supplements_use_only_exact_question_entities_and_original_metric_phrase():
    question, contract = partial_comparison()
    supplements = supplementary_requirement_queries(question, contract)
    assert supplements[0] == ("comparison:n_a:n_b", "Model A Model B parameter count")
    assert supplements[1] == ("n_a", "Model A parameter count")
    assert all("parameters" not in query for _, query in supplements)


def test_alias_candidate_is_verbatim_navigation_only_in_comparison_query():
    question, contract = partial_comparison(second_identity="alias_candidate")
    assert supplementary_requirement_queries(question, contract) == (
        ("comparison:n_a:n_b", "Model A Model B parameter count"),
        ("n_a", "Model A parameter count"),
    )


def test_comparison_emissions_query_adds_generic_ghg_terms_without_resolving_alias():
    question = Question("q_query_expansion_emissions",
        "How does Model A compare with Model B on training emissions?", "ratio")
    raw = blank_response(status="partially_resolved")
    raw.update(answer_type="comparison")
    raw["uncertainty_notes"] = ["Model identity remains partly unresolved."]
    raw["entities"] = [
        {"id": "e_a", "mention": "Model A", "role": "model", "identity_status": "alias_candidate", "candidate_mentions": []},
        {"id": "e_b", "mention": "Model B", "role": "model", "identity_status": "exact_mention", "candidate_mentions": []},
    ]
    raw["numerical_requirements"] = [
        {"id": "n_a", "about_entity_id": "e_a", "measure": "training emissions", "role": "operand",
         "requested_unit": "", "input_unit_candidates": [], "unit_dimension": "unknown", "required": True},
        {"id": "n_b", "about_entity_id": "e_b", "measure": "training emissions", "role": "operand",
         "requested_unit": "", "input_unit_candidates": [], "unit_dimension": "unknown", "required": True},
    ]
    raw["operations"] = [{"id": "op_ratio", "operator": "ratio",
        "operand_ids": ["n_a", "n_b"], "output_requirement_id": None}]
    contract = parse_requirement_response(raw, question)
    composite = supplementary_requirement_queries(question, contract)[0][1]
    assert composite == "Model A Model B training emissions GHG CO2e"
    assert "alias" not in composite.lower()


def test_wrapper_retains_native_planner_and_bounds_deduplicated_query_fanout():
    question, contract = partial_comparison()

    class Native:
        async def plan(self, text):
            assert text == question.question
            return [question.question, "Model A parameter count", "native query"]

    wrapper = RequirementAwareQueryPlanner(Native(), question, contract)
    queries = asyncio.run(wrapper.plan(question.question))
    assert queries[0] == question.question
    assert len(queries) <= 5
    assert queries.count("Model A parameter count") == 1
    assert "Model A Model B parameter count" in queries
    assert wrapper.last_trace["provider_calls_added"] == 0
    assert wrapper.last_trace["supplementary_query_count"] == 1
