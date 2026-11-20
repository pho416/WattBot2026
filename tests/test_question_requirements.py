"""Contract and canonical-path tests; fixture outputs do not test model semantics."""
import asyncio
import json
from pathlib import Path

import pytest

from wattbot.contracts import ContractError, Question
from wattbot.question_requirements import (
    COMPARATORS,
    ENTITY_ROLES,
    IDENTITY_STATES,
    INTERPRETATION_STATES,
    NUMERIC_ROLES,
    OPERATORS,
    QuestionRequirementPlanner,
    RELATION_INTERPRETATION_STATES,
    SCOPE_DIMENSIONS,
    SOURCE_KINDS,
    VALUE_TYPES,
    parse_requirement_response,
)


def blank_response(*, status="unresolved", note="Interpretation not established."):
    return {
        "schema_version": 1,
        "answer_type": "unknown",
        "target": {"kind": "unknown", "description": "Unresolved target",
                   "entity_id": None, "quantity_id": None, "relation_id": None},
        "entities": [], "facts": [], "relations": [], "numerical_requirements": [],
        "operations": [], "comparisons": [], "scopes": [], "table_requirements": [],
        "source_roles": [], "dependencies": [], "interpretation_status": status,
        "uncertainty_notes": [note] if status in {"ambiguous", "unresolved"} else [],
    }


def model_count_response(question, *, model="Model A", study="benchmark study",
                         metric="parameter count", relation="evaluates", year=None,
                         population=None, unit="parameters", dimension="count"):
    data = blank_response(status="resolved", note="")
    data.update(answer_type="scalar", target={"kind": "quantity", "description": metric,
        "entity_id": None, "quantity_id": "n_count", "relation_id": None})
    data["entities"] = [
        {"id": "e_study", "mention": study, "role": "benchmark", "identity_status": "exact_mention", "candidate_mentions": []},
        {"id": "e_model", "mention": model, "role": "model", "identity_status": "exact_mention", "candidate_mentions": []},
        {"id": "e_measure", "mention": metric, "role": "measurement", "identity_status": "exact_mention", "candidate_mentions": []},
    ]
    data["facts"] = [{"id": "f_count", "about_entity_id": "e_measure", "attribute": metric,
        "value_type": "numeric", "required": True}]
    data["relations"] = [
        {"id": "r_study_model", "subject_entity_id": "e_study", "predicate": relation,
         "object_entity_id": "e_model", "required": True, "interpretation": "resolved"},
        {"id": "r_model_measure", "subject_entity_id": "e_model", "predicate": "has_measurement",
         "object_entity_id": "e_measure", "required": True, "interpretation": "resolved"},
    ]
    data["numerical_requirements"] = [{"id": "n_count", "about_entity_id": "e_model", "measure": metric,
        "role": "answer", "requested_unit": unit, "input_unit_candidates": [],
        "unit_dimension": dimension, "required": True}]
    data["source_roles"] = [
        {"id": "sr_study_link", "role": "identify the study/benchmark-to-model relationship",
         "requirement_ids": ["r_study_model"], "source_kind": "benchmark_definition", "required": True},
        {"id": "sr_measure", "role": "identify the model measurement and value unit",
         "requirement_ids": ["r_model_measure", "f_count", "n_count"],
         "source_kind": "measurement_result", "required": True},
    ]
    data["dependencies"] = [
        {"id": "d_study", "prerequisite_id": "r_study_model", "dependent_id": "r_model_measure",
         "rationale": "Resolve which model belongs to the requested study first."},
        {"id": "d_measure", "prerequisite_id": "r_model_measure", "dependent_id": "f_count",
         "rationale": "Identify the model before selecting its measurement."},
    ]
    scopes = []
    if year:
        quote = f"in {year}"
        scopes.append({"id": "s_time", "dimension": "time", "question_quote": quote,
                       "entity_id": "e_study", "required": True})
    if population:
        scopes.append({"id": "s_population", "dimension": "population", "question_quote": population,
                       "entity_id": "e_study", "required": True})
    data["scopes"] = scopes
    if "table" in question.question.casefold():
        data["table_requirements"] = [{"id": "t_cell", "entity_id": "e_model",
            "row_role": "model identity row", "column_role": "requested metric column",
            "value_role": "answer value and unit", "scope_id": None, "required": True}]
    return data


def test_fact_and_directed_relation_requirements_are_separate_and_ordered():
    q = Question("private-id", "For Benchmark X, what parameter count was reported for Model A?", "parameters")
    contract = parse_requirement_response(model_count_response(q, study="Benchmark X"), q)

    assert contract.facts[0].attribute == "parameter count"
    assert [r.id for r in contract.relations] == ["r_study_model", "r_model_measure"]
    assert [(r.subject_entity_id, r.predicate, r.object_entity_id) for r in contract.relations] == [
        ("e_study", "evaluates", "e_model"), ("e_model", "has_measurement", "e_measure")]
    assert [d.prerequisite_id for d in contract.dependencies] == ["r_study_model", "r_model_measure"]
    assert contract.source_roles[0].requirement_ids == ("r_study_model",)
    assert not hasattr(contract.relations[0], "evidence_id")


def test_planner_prompt_exposes_every_parser_enum_value():
    question = Question("q", "For Benchmark X, what parameter count was reported for Model A?", "parameters")
    captured = {}

    def completion(_system, prompt):
        captured["prompt"] = prompt
        return {"content": model_count_response(question, study="Benchmark X")}

    contract = QuestionRequirementPlanner(completion).plan(question)
    prompt = captured["prompt"]
    assert contract.runtime_status == "model_response"
    assert contract.interpretation_status == "resolved"
    for field, values in (
        ("role", ENTITY_ROLES), ("identity_status", IDENTITY_STATES),
        ("value_type", VALUE_TYPES), ("interpretation", RELATION_INTERPRETATION_STATES),
        ("operator", OPERATORS), ("comparison_operator", COMPARATORS),
        ("dimension", SCOPE_DIMENSIONS), ("source_kind", SOURCE_KINDS),
        ("role", NUMERIC_ROLES),
    ):
        assert "one of: " + "|".join(sorted(values)) in prompt, field
    contract_guidance = json.loads(prompt)["required_output_contract"]
    assert set(contract_guidance["interpretation_status"].split("|")) == INTERPRETATION_STATES


def test_counterfactual_model_identity_changes_only_entity_linked_to_quantity():
    q = Question("q", "For Benchmark X, what parameter count was reported?", "parameters")
    left = parse_requirement_response(model_count_response(q, model="Model A", study="Benchmark X"), q)
    right = parse_requirement_response(model_count_response(q, model="Model B", study="Benchmark X"), q)
    assert left.entities[1].mention == "Model A" and right.entities[1].mention == "Model B"
    assert left.numerical_requirements[0].about_entity_id == right.numerical_requirements[0].about_entity_id == "e_model"
    assert left.relations[0].object_entity_id == right.relations[0].object_entity_id == "e_model"
    assert left.question_sha256 == right.question_sha256


def test_same_model_in_different_study_contexts_does_not_merge_study_relation():
    q = Question("q", "What parameter count did Model A have in each study?", "parameters")
    a = parse_requirement_response(model_count_response(q, model="Model A", study="Study Alpha"), q)
    b = parse_requirement_response(model_count_response(q, model="Model A", study="Study Beta"), q)
    assert a.entities[1].mention == b.entities[1].mention
    assert a.entities[0].mention != b.entities[0].mention
    assert a.relations[0].object_entity_id == b.relations[0].object_entity_id == "e_model"
    assert a.relations[0].subject_entity_id == b.relations[0].subject_entity_id == "e_study"


def test_benchmark_model_measurement_roles_are_not_interchangeable():
    q = Question("q", "In Benchmark X, what value belongs to the evaluated model?", "parameters")
    contract = parse_requirement_response(model_count_response(q, study="Benchmark X"), q)
    assert {e.role for e in contract.entities} == {"benchmark", "model", "measurement"}
    assert contract.relations[0].subject_entity_id == "e_study"
    assert contract.relations[0].object_entity_id == "e_model"
    assert contract.numerical_requirements[0].about_entity_id == "e_model"


def test_parameter_count_is_distinct_from_an_unrelated_numeric_attribute():
    q = Question("q", "How many parameters did Model A contain?", "parameters")
    params = parse_requirement_response(model_count_response(q, metric="parameter count"), q)
    gpu = parse_requirement_response(model_count_response(q, metric="GPU count"), q)
    assert params.facts[0].attribute == "parameter count"
    assert gpu.facts[0].attribute == "GPU count"
    assert params.numerical_requirements[0].measure != gpu.numerical_requirements[0].measure


@pytest.mark.parametrize("year", ["2024", "2023"])
def test_time_scope_is_an_explicit_question_requirement(year):
    q = Question("q", f"What parameter count was reported in {year}?", "parameters")
    contract = parse_requirement_response(model_count_response(q, year=year), q)
    assert contract.scopes[0].dimension == "time"
    assert contract.scopes[0].question_quote == f"in {year}"
    assert contract.scopes[0].entity_id == "e_study"


@pytest.mark.parametrize("population", ["adults", "all enrolled participants"])
def test_population_scope_counterfactual_is_preserved(population):
    q = Question("q", f"What parameter count applies to {population}?", "parameters")
    contract = parse_requirement_response(model_count_response(q, population=population), q)
    assert contract.scopes[0].dimension == "population"
    assert contract.scopes[0].question_quote == population


def test_unit_scale_and_dimension_are_typed_separately():
    energy_q = Question("q", "What energy use is shown in the table?", "kWh")
    energy = parse_requirement_response(model_count_response(energy_q, metric="energy use",
        unit="kWh", dimension="energy"), energy_q)
    power_q = Question("q", "What power is shown in the table?", "MW")
    power = parse_requirement_response(model_count_response(power_q, metric="power",
        unit="MW", dimension="power"), power_q)
    assert energy.numerical_requirements[0].input_unit_candidates == ()
    assert energy.numerical_requirements[0].requested_unit == "kWh"
    assert energy.numerical_requirements[0].unit_dimension == "energy"
    assert power.numerical_requirements[0].requested_unit == "MW"
    assert power.numerical_requirements[0].unit_dimension == "power"


def test_multisource_roles_remain_independent():
    q = Question("q", "Which study method and parameter count apply to Model A?", "parameters")
    contract = parse_requirement_response(model_count_response(q), q)
    assert len(contract.source_roles) == 2
    assert contract.source_roles[0].requirement_ids != contract.source_roles[1].requirement_ids
    assert contract.source_roles[0].source_kind == "benchmark_definition"
    assert contract.source_roles[1].source_kind == "measurement_result"


def test_table_question_has_explicit_row_column_value_contract():
    q = Question("q", "Using the table, what parameter count belongs to Model A?", "parameters")
    contract = parse_requirement_response(model_count_response(q), q)
    table = contract.table_requirements[0]
    assert table.row_role == "model identity row"
    assert table.column_role == "requested metric column"
    assert table.value_role == "answer value and unit"


def test_paraphrased_relation_is_a_directed_edge_not_a_fact_claim():
    q = Question("q", "What parameter count belongs to the model assessed under Benchmark X?", "parameters")
    contract = parse_requirement_response(model_count_response(q, study="Benchmark X",
        relation="assessed_under"), q)
    edge = contract.relations[0]
    assert edge.direction == "subject_to_object"
    assert edge.predicate == "assessed_under"
    assert edge.subject_entity_id != edge.object_entity_id


def test_comparison_has_two_operand_requirements_and_a_separate_operation():
    q = Question("q", "What is the ratio of Model A to Model B parameter counts?", "ratio")
    data = blank_response(status="resolved", note="")
    data.update(answer_type="comparison", target={"kind": "quantity", "description": "ratio of parameter counts",
        "entity_id": None, "quantity_id": "n_ratio", "relation_id": None})
    data["entities"] = [
        {"id": "e_a", "mention": "Model A", "role": "model", "identity_status": "exact_mention", "candidate_mentions": []},
        {"id": "e_b", "mention": "Model B", "role": "model", "identity_status": "exact_mention", "candidate_mentions": []},
    ]
    data["numerical_requirements"] = [
        {"id": "n_a", "about_entity_id": "e_a", "measure": "parameter count", "role": "operand",
         "requested_unit": "", "input_unit_candidates": ["parameters"], "unit_dimension": "count", "required": True},
        {"id": "n_b", "about_entity_id": "e_b", "measure": "parameter count", "role": "operand",
         "requested_unit": "", "input_unit_candidates": ["parameters"], "unit_dimension": "count", "required": True},
        {"id": "n_ratio", "about_entity_id": None, "measure": "ratio of parameter counts", "role": "answer",
         "requested_unit": "ratio", "input_unit_candidates": [], "unit_dimension": "dimensionless", "required": True},
    ]
    data["operations"] = [{"id": "op_ratio", "operator": "ratio", "operand_ids": ["n_a", "n_b"],
                           "output_requirement_id": "n_ratio"}]
    data["comparisons"] = [{"id": "c_ratio", "left_requirement_id": "n_a", "right_requirement_id": "n_b",
                            "comparison_operator": "ratio_of", "requested_output": "Model A divided by Model B"}]
    contract = parse_requirement_response(data, q)
    assert contract.operations[0].operand_ids == ("n_a", "n_b")
    assert contract.comparisons[0].left_requirement_id != contract.comparisons[0].right_requirement_id


def test_ambiguous_identity_is_retained_with_candidate_mentions():
    q = Question("q", "What did the Atlas study report?", "is_blank")
    data = blank_response(status="ambiguous", note="Atlas could refer to two studies.")
    data["entities"] = [{"id": "e_atlas", "mention": "Atlas", "role": "study", "identity_status": "ambiguous",
                         "candidate_mentions": ["Atlas cohort A", "Atlas cohort B"]}]
    contract = parse_requirement_response(data, q)
    assert contract.interpretation_status == "ambiguous"
    assert contract.entities[0].candidate_mentions == ("Atlas cohort A", "Atlas cohort B")


def test_unresolved_question_fallback_does_not_guess_or_claim_support():
    q = Question("q", "What is the relationship in the described study?", "is_blank")
    contract = QuestionRequirementPlanner(None).plan(q)
    assert contract.runtime_status == "unresolved_fallback"
    assert contract.interpretation_status == "unresolved"
    assert contract.entities == contract.facts == contract.relations == ()
    assert "evidence sufficiency" in contract.uncertainty_notes[0].casefold()
    assert contract.fallback_reason == "semantic_model_backend_unavailable"


@pytest.mark.parametrize("answer_type", ["scalar", "categorical", "boolean", "list", "pair", "range", "comparison", "unknown"])
def test_typed_answer_forms_are_supported(answer_type):
    q = Question("q", "Question interpretation is pending.", "unknown")
    data = blank_response()
    data["answer_type"] = answer_type
    contract = parse_requirement_response(data, q)
    assert contract.answer_type == answer_type


def test_adapter_uses_only_question_unit_and_allowlisted_metadata_and_records_hashes():
    q = Question("gold-label-must-not-be-sent", "What parameter count was reported?", "parameters")
    seen = {}

    def backend(system, prompt):
        seen.update(system=system, prompt=json.loads(prompt))
        return {"content": json.dumps(model_count_response(q)), "response_id": "fixture-response", "model": "fixture-only"}

    contract = QuestionRequirementPlanner(backend).plan(q, {"time_scope": "2024"})
    assert "gold-label-must-not-be-sent" not in json.dumps(seen)
    assert "expected_answer" not in seen["prompt"]
    assert "retrieved_evidence" not in seen["prompt"]
    assert seen["prompt"]["authorized_question_metadata"] == {"time_scope": "2024"}
    assert contract.runtime_status == "model_response"
    assert contract.response_id == "fixture-response"
    assert contract.prompt_sha256 and contract.response_sha256


@pytest.mark.parametrize("metadata", [{"answer_value": "secret"}, {"ref_id": "gold"}, {"source_text": "source"}])
def test_unauthorized_question_metadata_fails_closed_without_call(metadata):
    called = []
    q = Question("q", "What?", "is_blank")
    contract = QuestionRequirementPlanner(lambda *_: called.append(True)).plan(q, metadata)
    assert not called
    assert contract.runtime_status == "unresolved_fallback"
    assert contract.fallback_reason == "invalid_question_metadata"


def test_source_support_fields_are_rejected_in_question_only_response():
    q = Question("q", "What parameter count was reported?", "parameters")
    data = model_count_response(q)
    data["evidence_supported_relations"] = ["r_study_model"]
    contract = QuestionRequirementPlanner(lambda *_: data).plan(q)
    assert contract.runtime_status == "unresolved_fallback"
    assert contract.fallback_reason == "invalid_model_response"
    assert not contract.relations


def test_invalid_relation_endpoint_unit_and_scope_are_rejected():
    q = Question("q", "What parameter count in 2024?", "parameters")
    cases = []
    relation = model_count_response(q, year="2024")
    relation["relations"][0]["object_entity_id"] = "missing"
    cases.append(relation)
    unit = model_count_response(q, year="2024")
    unit["numerical_requirements"][0]["requested_unit"] = "MW"
    cases.append(unit)
    scope = model_count_response(q, year="2023")
    cases.append(scope)
    for data in cases:
        fallback = QuestionRequirementPlanner(lambda *_args, _data=data: _data).plan(q)
        assert fallback.interpretation_status == "unresolved"


def test_cyclic_dependencies_and_duplicate_cross_type_ids_are_rejected():
    q = Question("q", "For Benchmark X, what parameter count was reported?", "parameters")
    cycle = model_count_response(q, study="Benchmark X")
    cycle["dependencies"].append({"id": "d_back", "prerequisite_id": "f_count", "dependent_id": "r_study_model",
                                  "rationale": "Synthetic cycle control."})
    with pytest.raises(ContractError, match="acyclic"):
        parse_requirement_response(cycle, q)
    duplicate = model_count_response(q, study="Benchmark X")
    duplicate["facts"][0]["id"] = "r_study_model"
    with pytest.raises(ContractError, match="unique across"):
        parse_requirement_response(duplicate, q)


def test_canonical_kohaku_answer_invokes_opt_in_planner_before_retrieval(monkeypatch, tmp_path):
    from wattbot import kohaku_live
    from wattbot.kohaku_production import KohakuWattBot
    from wattbot.api_budget import ModelLimit

    q = Question("synthetic", "For Benchmark X, what parameter count was reported?", "parameters")
    order = []
    data = model_count_response(q, study="Benchmark X")

    def backend(system, prompt):
        order.append("semantic_plan")
        return {"content": json.dumps(data), "response_id": "test-response", "model": "test-only"}

    class Budget:
        def __init__(self): self.entries = []
        def _read(self): return {"entries": self.entries}
        def call(self, *args, **kwargs): raise AssertionError("No model call is allowed in this test")

    policy = tmp_path / "policy.json"
    policy.write_text(json.dumps({"primary_backbone": "kohaku_source_native", "answer_head": "native",
                                  "question_requirement_planning": True}), encoding="utf-8")
    bot = KohakuWattBot(tmp_path, tmp_path, tmp_path, Budget(),
        ModelLimit("example/model", "0.1", "0.1", 4096), policy,
        requirement_planner=QuestionRequirementPlanner(backend))

    class Pipeline:
        pass

    def make_pipeline(*args):
        order.append("pipeline")
        return object(), Pipeline()

    async def fake_answer(module, pipeline, question):
        order.append("native_answer")
        return {"id": question.id, "status": "answer", "answer_type": "scalar",
            "submission": {"id": question.id, "answer_value": "1", "answer_unit": question.answer_unit,
                           "ref_id": '["source"]', "explanation": "Offline integration fixture."},
            "evidence": [], "native_answer": {}, "retrieval_queries": [], "prompt": "", "raw_response": "{}"}

    monkeypatch.setattr(kohaku_live, "pipeline", make_pipeline)
    monkeypatch.setattr(kohaku_live, "answer", fake_answer)
    result = asyncio.run(bot.answer(q))
    assert order == ["semantic_plan", "pipeline", "native_answer"]
    assert result["question_requirements"]["relations"][0]["predicate"] == "evaluates"
    assert result["question_requirements"]["runtime_status"] == "model_response"

    order.clear()
    off_policy = tmp_path / "policy-off.json"
    off_policy.write_text(json.dumps({"primary_backbone": "kohaku_source_native", "answer_head": "native",
                                     "question_requirement_planning": False}), encoding="utf-8")
    off_bot = KohakuWattBot(tmp_path, tmp_path, tmp_path, Budget(),
        ModelLimit("example/model", "0.1", "0.1", 4096), off_policy)
    off_result = asyncio.run(off_bot.answer(q))
    assert order == ["pipeline", "native_answer"]
    assert "question_requirements" not in off_result
    assert off_bot.last_question_requirements is None


def test_canonical_profiles_keep_semantic_planning_off():
    from wattbot.submission_run import canonical_profile
    root = Path(__file__).resolve().parents[1]
    for profile in ("baseline", "control", "candidate"):
        _, config, _ = canonical_profile(root, profile)
        assert config["question_requirement_planning"] is False

