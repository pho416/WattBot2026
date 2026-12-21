from dataclasses import asdict
import pytest

from wattbot.contracts import ContractError, EvidencePacket, Question, SourceSpan
from wattbot.evidence.ordering import build_prompt, order_evidence


def packet(identifier, doc, text, page=1, source="a" * 64):
    span = SourceSpan(0, len(text), text)
    return EvidencePacket(identifier, doc, identifier, page, source, text, [span])


def test_off_by_default_is_exact_identity_order_and_does_not_rewrite_packets():
    q = Question("synthetic", "In a campus cooling evaluation, what load did the test chiller reach?", "MW")
    items = [packet("distractor", "other", "A chiller had 41 MW capacity."),
             packet("support", "study", "Campus cooling evaluation: the test chiller reached 41 MW.")]
    before = [asdict(item) for item in items]

    ordered, trace = order_evidence(q, items)

    assert ordered == items
    assert trace["enabled"] is False
    assert [asdict(item) for item in items] == before


def test_relevance_order_promotes_same_study_relation_without_cross_study_join():
    q = Question("synthetic", "In the campus cooling evaluation, what load did the test chiller reach?", "MW")
    wrong_study = packet("wrong-study", "paper-b", "A chiller had a rated capacity of 41 MW.", source="b" * 64)
    unrelated_same_study = packet("same-study-background", "paper-a", "We measured cooling demand in a campus building.", page=2)
    relation_passage = packet("same-study-relation", "paper-a",
        "Campus cooling evaluation: the test chiller reached a load of 41 MW.", page=7)

    ordered, trace = order_evidence(q, [wrong_study, unrelated_same_study, relation_passage], enabled=True)

    assert ordered[0].doc_id == "paper-a"
    assert [p.id for p in ordered] == ["same-study-background", "same-study-relation", "wrong-study"]
    assert trace["groups"][0]["packet_ids"] == ["same-study-background", "same-study-relation"]
    assert {p.id for p in ordered} == {p.id for p in [wrong_study, unrelated_same_study, relation_passage]}
    assert len({p.source_sha256 for p in ordered if p.doc_id == "paper-a"}) == 1
    assert ordered[0].text == unrelated_same_study.text
    assert ordered[1].text == relation_passage.text


def test_prompt_reordering_preserves_content_and_checks_request_budget():
    q = Question("synthetic", "campus cooling evaluation test chiller load", "MW")
    items = [packet("noise", "noise", "Small unrelated passage."),
             packet("source", "source", "Campus cooling evaluation: test chiller reached 41 MW.")]
    render = lambda question, evidence: question.question + "\n" + "\n".join(p.id + ":" + p.text for p in evidence)
    original = render(q, items)
    budget = len(original)
    prompt, trace = build_prompt(q, items, render, enabled=True,
                                 request_check=lambda value: (_ for _ in ()).throw(ContractError("over cap"))
                                 if len(value) > budget else None)
    assert len(prompt) == budget
    assert "source:Campus cooling evaluation" in prompt
    assert set(trace["packet_ids"]) == {"noise", "source"}


def test_candidate_json_plan_drops_only_false_question_opener_entity():
    q = Question("synthetic", "In a benchmark, how many parameters does Gemma2 have?", "parameters")
    items = [packet("source", "study", "Gemma2 benchmark result: 7 billion parameters."),
             packet("other", "other", "Noise.")]

    def render(question, evidence):
        import json
        return json.dumps({"question_evidence_requirements": {
            "question": question.question, "entities": ["In", "Gemma2"]},
            "question_contract": {"entities": ["In", "Gemma2"]},
            "sources": [{"id": p.id, "text": p.text} for p in evidence]})

    prompt, trace = build_prompt(q, items, render, enabled=True)
    import json
    payload = json.loads(prompt)
    assert payload["question_evidence_requirements"]["entities"] == ["Gemma2"]
    assert payload["question_contract"]["entities"] == ["Gemma2"]
    assert [item["id"] for item in payload["sources"]] == ["source", "other"]
    assert trace["removed_false_question_opener_entity"] is True

    indium = Question("synthetic", "What is the atomic number of In?", "number")
    prompt, trace = build_prompt(indium, items, lambda q, evidence: json.dumps(
        {"question_contract": {"entities": ["In"]}}), enabled=True)
    assert json.loads(prompt)["question_contract"]["entities"] == ["In"]
    assert trace["removed_false_question_opener_entity"] is False


def test_budget_rejection_falls_back_to_original_order_and_never_drops_packet():
    q = Question("synthetic", "campus cooling evaluation test chiller load", "MW")
    items = [packet("noise", "noise", "Unrelated passage."),
             packet("source", "source", "Campus cooling evaluation: test chiller reached 41 MW.")]
    render = lambda question, evidence: "|".join(p.id + ":" + p.text for p in evidence)
    original = render(q, items)

    def check(candidate):
        if candidate.startswith("source:"):
            raise ContractError("synthetic order-specific cap rejection")

    prompt, trace = build_prompt(q, items, render, enabled=True, request_check=check)
    assert prompt == original
    assert trace["reason"] == "budget_fallback"
    assert trace["packet_ids"] == ["noise", "source"]


def test_same_source_answer_packet_stays_citable_for_single_passage_fact():
    q = Question("synthetic", "Which accelerator is described as underutilized at this request rate?", "is_blank")
    answer = packet("answer", "study", "At 1-2 requests/s, H100 is significantly underutilized.", page=4)
    distractor = packet("other", "other-study", "A100 is used for training benchmarks.", page=2, source="b" * 64)
    ordered, trace = order_evidence(q, [distractor, answer], enabled=True)
    assert ordered[0].id == "answer"
    assert ordered[0].doc_id == "study" and ordered[0].page == 4
    assert ordered[0].source_sha256 == answer.source_sha256
    assert trace["packet_ids"] == ["answer", "other"]


def test_q222_style_table_packet_is_atomic_and_retains_original_bindings():
    q = Question("synthetic", "How many times greater are Gemma2 training emissions than BLOOM?", "multiplier")
    table = packet("gao-table", "gao2025",
        "BLOOM | training emissions | 50.5\nGemma2 | training emissions | 1247.61", page=21)
    table.source_kind = "original_pdf_geometry_table"
    table.table = {"header": {"cells": ["Model", "Metric", "Value"]},
                   "rows": [{"cells": ["BLOOM", "training emissions", "50.5"]},
                            {"cells": ["Gemma2", "training emissions", "1247.61"]}]}
    distractor = packet("noise", "other-study", "Cloud models use GPUs for inference.", source="b" * 64)
    before = asdict(table)

    ordered, _ = order_evidence(q, [distractor, table], enabled=True)

    assert ordered[0].id == "gao-table"
    assert asdict(ordered[0]) == before
    assert ordered[0].source_sha256 == table.source_sha256
    assert ordered[0].table == table.table


def test_integration_orders_only_the_proof_prompt_and_records_feature_trace(monkeypatch, tmp_path):
    import asyncio
    import json
    from types import SimpleNamespace
    from wattbot.evidence import selection as evidence_selection; from wattbot.native import kohaku_production

    question = Question("synthetic", "In the campus cooling evaluation, what load did the test chiller reach?", "MW")
    noise = packet("noise", "noise", "A campus survey measured attendance.", source="b" * 64)
    target = packet("target", "study", "Campus cooling evaluation: the test chiller reached a load of 41 MW.")
    captured = {}

    def render(root, q, packets, issues=()):
        return json.dumps({"question_evidence_requirements": {"entities": ["In", "campus"]},
                           "sources": [p.id for p in packets], "issues": list(issues)})

    monkeypatch.setattr(evidence_selection, "selection_prompt", render)
    monkeypatch.setattr(kohaku_production, "native_packets", lambda native, corpus: [noise, target])
    monkeypatch.setattr(kohaku_production, "preserve_categorical_scope", lambda result, native: result)

    class Diagnostics:
        def __init__(self): self.events = []
        def record(self, stage, **values): self.events.append((stage, values))
        def packed_prompt(self, question, packets, prompt): pass
        def commit(self): pass

    class Completion:
        calls = []

    diagnostics = Diagnostics()
    diagnostics.question_id = question.id
    bot = kohaku_production.KohakuWattBot.__new__(kohaku_production.KohakuWattBot)
    bot.root = tmp_path
    bot.corpus = object()
    bot.head = "source_bound_scientific"
    bot.evidence_selection = True
    bot.source_span_selection = False
    bot.evidence_ordering = True
    bot.question_page_recovery = False
    bot.scope_operand_selection = False
    bot.operand_query_fallback = False
    bot.source_operand_verification = False
    bot.table_geometry_adapter = False
    bot.diagnostics = diagnostics
    bot._table_cache = {}

    def fake_refine(q, native, packets, complete, **options):
        before = [p.id for p in packets]
        prompt = json.loads(options["prompt_builder"](q, packets, ["retry issue"]))
        captured.update(before=before, after=prompt["sources"], entities=prompt["question_evidence_requirements"]["entities"])
        return {"submission": native["submission"]}

    monkeypatch.setattr(kohaku_production, "refine", fake_refine)
    native = {"evidence": [], "submission": {"answer_value": "is_blank"}}
    asyncio.run(bot.refine_native(question, native, complete=Completion()))

    assert captured["before"] == ["noise", "target"]
    assert captured["after"] == ["target", "noise"]
    assert set(captured["before"]) == set(captured["after"])
    assert captured["entities"] == ["campus"]
    assert diagnostics.events[0][0] == "evidence_ordering"
    assert diagnostics.events[0][1]["packet_ids"] == ["target", "noise"]


def test_all_canonical_profiles_keep_ordering_off_by_default():
    from pathlib import Path
    from wattbot.native.submission_run import canonical_profile

    root = Path(__file__).resolve().parents[1]
    for name in ("baseline", "control", "candidate"):
        _, config, _ = canonical_profile(root, name)
        assert config["evidence_ordering"] is False


def test_ordering_does_not_turn_an_insufficient_reply_into_an_answer():
    import json
    from wattbot.grounding.scientific import refine
    from wattbot.contracts import EvidenceError

    question = Question("synthetic", "What load did the prototype reach in the field evaluation?", "MW")
    packets = [packet("number", "unrelated-study", "A different device reached 41 MW."),
               packet("scope", "background", "The field evaluation describes the prototype." )]
    ordered, _ = order_evidence(question, packets, enabled=True)
    native = {"status": "abstain", "submission": {"answer_value": "is_blank", "ref_id": "is_blank"}}
    insufficient = {"status": "insufficient", "missing": ["A source passage linking the prototype to a measured load."],
                    "explanation": "The supplied passages do not bind a load to this prototype."}

    with pytest.raises(EvidenceError, match="unresolved"):
        refine(question, native, ordered,
               lambda *unused: {"content": json.dumps(insufficient)},
               max_attempts=1, reject_native_fallback=True)
