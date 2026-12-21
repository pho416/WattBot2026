"""Offline canonical q222 partial-requirement propagation diagnostic.

STEP01 and native query-planner outputs are replayed from authenticated prior
provider response artifacts at their completion boundaries. Embeddings,
initial retrieval, deterministic coverage, targeted local recovery and Step04
readiness use the canonical production implementations. No provider dispatch is
possible in this script.
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import os
from pathlib import Path
import sys
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT), str(Path(__file__).parent)]

from canonical_offline import configuration, zero_dispatch
from live_semantic_diagnostic import cache_environment, model_path
from wattbot.native import kohaku_live, submission_run as canonical
from wattbot.generation.api_budget import ModelLimit
from wattbot.common import file_hash
from wattbot.contracts import Question
from wattbot.evidence.chains import canonical_kohaku_evidence
from wattbot.evidence.chains import EvidenceCoverageDiagnostics, KohakuEvidence
from wattbot.native.submission_run import SubmissionKohakuWattBot
from wattbot.evidence.question_requirements import QuestionRequirementPlanner
from wattbot.retrieval.query_expansion import RequirementAwareQueryPlanner
from wattbot.evidence.semantic_runtime import build_semantic_adapters
from wattbot.evidence.semantic_navigation import claim_chain_readiness, prepare_view
from wattbot.grounding.scientific import native_packets
from wattbot.submission.serialization import serialize_answer
from wattbot.storage import save


OUT = ROOT / "outputs/research/semantic_evidence_program/partial_requirement_orchestration_20261118/diagnostic_iteration14"
RUN_A = ROOT / "outputs/runs/partial_requirement_orchestration_20261118_iteration14_A"
RUN_B = ROOT / "outputs/runs/partial_requirement_orchestration_20261118_iteration14_B"
STEP01_RESPONSE = ROOT / "outputs/research/backbone_api_budget/allocations/canonical_caea9e861236925d51ed/response-0001.json"
NATIVE_PLANNER_RESPONSE = ROOT / "outputs/research/backbone_api_budget/allocations/canonical_caea9e861236925d51ed/response-0002.json"
PROFILE_CONFIG = ROOT / "archive/repro/local/semantic_runtime.json"


def canonical_json(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def sha(value):
    return hashlib.sha256(canonical_json(value).encode("utf-8")).hexdigest()


def response_content(path):
    response = json.loads(path.read_text(encoding="utf-8"))
    content = response["choices"][0]["message"]["content"]
    if not isinstance(content, str):
        raise RuntimeError("Recorded completion content is not text")
    return response, content


class NoDispatchBudget:
    def __init__(self):
        self.dispatch_attempts = 0

    def begin(self, _question_id):
        return None

    def begin_question(self, _question_id):
        return None

    def call(self, *_args, **_kwargs):
        self.dispatch_attempts += 1
        raise AssertionError("Offline orchestration attempted a provider dispatch")


class FrozenRequirementCompletion:
    def __init__(self, raw_response, response_id, model):
        self.raw_response, self.response_id, self.model = raw_response, response_id, model
        self.boundary_calls = []

    def __call__(self, system, prompt):
        self.boundary_calls.append({"system_sha256": hashlib.sha256(system.encode()).hexdigest(),
            "prompt_sha256": hashlib.sha256(prompt.encode()).hexdigest(),
            "response_id": self.response_id, "model": self.model,
            "replay": "FROZEN_PROVIDER_RESPONSE_AT_STEP01_COMPLETION_BOUNDARY"})
        return {"content": self.raw_response, "response_id": self.response_id, "model": self.model}


class FrozenNativePlanner:
    def __init__(self, question, queries, response_id):
        self.question, self.queries, self.response_id = question, tuple(queries), response_id

    async def plan(self, question):
        if question != self.question:
            raise RuntimeError("Only the recorded canonical q222 native-planner request may be replayed")
        return list(self.queries)


def read_q222():
    inputs = json.loads((ROOT / "outputs/runs/live_semantic_diagnostic_20261118_attempt04/inputs.json").read_text(encoding="utf-8"))
    row = next(row for row in inputs if row["id"] == "q222")
    return Question(row["id"], row["question"], row["answer_unit"])


def prepare_profile(profile, run_dir):
    output = OUT / ("prepare_" + profile)
    output.mkdir(parents=True, exist_ok=True)
    local_config_dir = output / "local_config"
    local_config_dir.mkdir(exist_ok=True)
    profile_config_path = output / (profile + ".path_config.json")
    profile_config = json.loads(PROFILE_CONFIG.read_text(encoding="utf-8"))
    profile_config["profile"] = profile
    save(profile_config_path, profile_config)
    local_profile, equivalence = configuration(profile_config_path, local_config_dir)
    original_resolver = kohaku_live.workspace_path
    with patch.object(canonical, "canonical_profile", local_profile), \
         patch.object(kohaku_live, "workspace_path",
            lambda root, value: model_path(root, value, original_resolver)), \
         patch.object(canonical, "configure_native_environment", cache_environment), \
         zero_dispatch():
        protocol = canonical.canonical_prepare(ROOT, run_dir, profile, "smoke")
    return protocol, file_hash(output / "local_config/PATH_ONLY_EQUIVALENCE.json")


def native_record(retrieval):
    records = []
    for snippet in retrieval.snippets:
        metadata = dict(snippet.metadata)
        records.append({"doc_id": metadata.get("document_id"), "node_id": snippet.node_id,
            "text": snippet.text, "page": metadata.get("page"), "metadata": metadata})
    return {"evidence": records, "retrieval_queries": retrieval.question,
        "status": "abstain", "submission": {"id": "q222", "answer_value": "is_blank",
            "answer_unit": "multiplier", "ref_id": "is_blank",
            "explanation": "Offline retrieval diagnostic; no native synthesis was requested."}}


async def main():
    OUT.mkdir(parents=True, exist_ok=True)
    if any((OUT / name).exists() for name in ("machine_receipts.json", "OFFLINE_PARTIAL_ORCHESTRATION_REPORT.md")):
        raise RuntimeError("Output receipts already exist; refusing to overwrite")
    index_path = ROOT / "outputs/research/backbone_duel_20261114/kohaku_index/native.db"
    index_sha_before = file_hash(index_path)
    question = read_q222()
    question_sha = hashlib.sha256((question.question + "\0" + question.answer_unit).encode()).hexdigest()
    step1_raw_response, step1_raw = response_content(STEP01_RESPONSE)
    native_planner_response, native_planner_text = response_content(NATIVE_PLANNER_RESPONSE)
    native_queries = json.loads(native_planner_text)["queries"]
    if step1_raw_response.get("provider") != "Wafer" or native_planner_response.get("provider") != "Wafer":
        raise RuntimeError("Frozen response provider identity differs from the verified route")
    step1_completion = FrozenRequirementCompletion(step1_raw, step1_raw_response["id"], step1_raw_response["model"])

    protocol_a, equivalence_a = prepare_profile("candidate", RUN_A)
    protocol_b, equivalence_b = prepare_profile("semantic_candidate", RUN_B)
    if (protocol_a["index"] != protocol_b["index"] or protocol_a["pdf_hashes"] != protocol_b["pdf_hashes"] or
            protocol_a["limits"] != protocol_b["limits"] or protocol_a["native_parameters"] != protocol_b["native_parameters"]):
        raise RuntimeError("A/B offline profiles are not aligned on source, index, model limits or native settings")

    environment = cache_environment(ROOT)
    # Pipeline construction requires a nonempty key string even when no chat
    # method is called. The sentinel cannot authorize requests; zero_dispatch
    # rejects transport/SharedBudget calls for the entire run.
    credential_in_environment = bool(os.environ.get("OPENROUTER_API_KEY"))
    if not credential_in_environment:
        os.environ["OPENROUTER_API_KEY"] = "OFFLINE_NO_DISPATCH_SENTINEL"
    original_resolver = kohaku_live.workspace_path
    with patch.object(kohaku_live, "workspace_path",
            lambda root, value: model_path(root, value, original_resolver)), zero_dispatch():
        budget = NoDispatchBudget()
        limits = ModelLimit(**protocol_b["limits"])
        planner, assessor = build_semantic_adapters(budget, limits, protocol_b)
        # Keep the actual QuestionRequirementPlanner parser/contract. Only its
        # completion boundary replays the authenticated recorded response.
        planner.complete = step1_completion
        bot = SubmissionKohakuWattBot(ROOT, Path(protocol_b["reference"]),
            Path(protocol_b["index"]), budget, limits, Path(protocol_b["policy"]),
            native_tag=protocol_b["native_tag"], scientific_tag=protocol_b["scientific_tag"],
            requirement_planner=planner, semantic_relation_assessor=assessor)
        bot.native_budget.begin(question.id)
        requirements = await bot.plan_question_requirements(question)
        if requirements is None or requirements.interpretation_status != "partially_resolved":
            raise RuntimeError("Authentic STEP01 replay did not reproduce the recorded partial typed contract")
        module, pipeline = kohaku_live.pipeline(ROOT, Path(protocol_b["reference"]),
            Path(protocol_b["index"]), bot.native_budget, limits, question.id)
        bot.module, bot.pipeline = module, pipeline

        frozen_native = FrozenNativePlanner(question.question, native_queries, native_planner_response["id"])
        pipeline._planner = frozen_native
        retrieval_a = await pipeline.retrieve(question.question, top_k=16, bm25_top_k=0)
        native_a = native_record(retrieval_a)

        expansion = RequirementAwareQueryPlanner(frozen_native, question, requirements)
        pipeline._planner = expansion
        retrieval_b = await pipeline.retrieve(question.question, top_k=16, bm25_top_k=0)
        native_b = native_record(retrieval_b)

        coverage = await bot.assess_semantic_evidence(question, native_b, requirements)
        recovery = await bot.recover_evidence_gaps(question, requirements, native_b, coverage)
        view, view_reason = prepare_view(question, requirements, coverage,
            tuple(bot.last_kohaku_evidence), recovery)
        ready, readiness_reason, target_chain_id = claim_chain_readiness(requirements, view)
        refused, proof_calls = await bot.refine_native(question, native_b,
            complete=lambda *_args: (_ for _ in ()).throw(AssertionError("Proof completion must remain gated")))
        final = serialize_answer(question, refused)
        if proof_calls or budget.dispatch_attempts:
            raise RuntimeError("Provider dispatch was attempted in the zero-dispatch run")

    def retrieval_receipt(retrieval, native, query_trace):
        records = native["evidence"]
        return {"query_trace": query_trace, "packet_count": len(records),
            "document_page_pairs": sorted({(row.get("doc_id"), row.get("page")) for row in records},
                key=lambda item: (str(item[0]), item[1] or 0)),
            "source_ids": [{"id": row["node_id"], "doc_id": row["doc_id"], "page": row.get("page"),
                "source_sha256": row.get("metadata", {}).get("source_sha256"),
                "packet_sha256": hashlib.sha256(row["text"].encode()).hexdigest()} for row in records],
            "retrieval_question": retrieval.question}

    a_trace = {"mode": "FROZEN_PLANNER_REPLAY", "response_id": native_planner_response["id"],
        "queries": [{"query": q, "origin": "frozen_native_planner"} for q in native_queries],
        "provider_calls": 0}
    b_trace = expansion.last_trace
    a_receipt = retrieval_receipt(retrieval_a, native_a, a_trace)
    b_receipt = retrieval_receipt(retrieval_b, native_b, b_trace)
    before_ids = {row["node_id"] for row in native_a["evidence"]}
    after_ids = {row["node_id"] for row in native_b["evidence"]}
    added_ids, dropped_ids = sorted(after_ids - before_ids), sorted(before_ids - after_ids)
    step2_rows = [{"requirement_id": row.requirement_id, "requirement_type": row.requirement_type,
        "assessment": row.assessment.value, "support_state": row.support_state.value,
        "source_context_state": row.source_context_state.value,
        "support_ids": [anchor.evidence_id for anchor in row.support_anchors],
        "candidate_ids": [anchor.evidence_id for anchor in row.candidate_anchors],
        "contradictory_ids": [anchor.evidence_id for anchor in row.contradictory_anchors],
        "reason": row.reason} for row in coverage.requirements]
    recovery_rows = [{"requirement_id": row.requirement_id, "route": row.route.value,
        "origin": row.origin.value, "channel": row.channel.value,
        "assessment": row.assessment.value,
        "query": None if row.query is None else {"query_id": row.query.query_id,
            "query_text": row.query.query_text, "target": row.query.target.strategy if row.query.target else None},
        "reason": row.reason} for row in recovery.final_decision.requirements]
    machine = {"schema_version": 1, "provider_dispatch_count": 0,
        "frozen_step01_response": {"path": str(STEP01_RESPONSE), "response_id": step1_raw_response["id"],
            "response_sha256": file_hash(STEP01_RESPONSE), "planner_output_sha256": requirements.response_sha256,
            "question_sha256": question_sha, "status": requirements.interpretation_status,
            "completion_boundary_replay": step1_completion.boundary_calls},
        "frozen_native_planner_response": {"path": str(NATIVE_PLANNER_RESPONSE),
            "response_id": native_planner_response["id"], "response_sha256": file_hash(NATIVE_PLANNER_RESPONSE),
            "queries": native_queries},
        "question": {"id": question.id, "text": question.question, "answer_unit": question.answer_unit,
            "sha256": question_sha},
        "configurations": {"A": {"profile": "candidate", "protocol_sha256": file_hash(RUN_A / "protocol.json"),
            "profile_sha256": protocol_a["profile_sha256"], "configuration_fingerprint": sha({
                "protocol": file_hash(RUN_A / "protocol.json"), "profile": protocol_a["profile_sha256"],
                "index": file_hash(index_path), "model": protocol_a["limits"]["model"]}),
            "path_equivalence_sha256": equivalence_a},
            "B": {"profile": "semantic_candidate", "protocol_sha256": file_hash(RUN_B / "protocol.json"),
                "profile_sha256": protocol_b["profile_sha256"], "configuration_fingerprint": sha({
                    "protocol": file_hash(RUN_B / "protocol.json"), "profile": protocol_b["profile_sha256"],
                    "index": file_hash(index_path), "model": protocol_b["limits"]["model"]}),
                "path_equivalence_sha256": equivalence_b}},
        "assets": {"index_sha256_before": index_sha_before, "index_sha256_after": file_hash(index_path),
            "pdf_manifest_sha256": sha(protocol_b["pdf_hashes"]), "cached_model_snapshot": str(ROOT / "outputs/research/semantic_evidence_program/step6/run_20261118T062602Z/runtime3/local_model_snapshot"),
            "embedding_inference": "executed locally for actual native retrieve(); no model download"},
        "A_actual_native_retrieval": a_receipt,
        "B_actual_native_retrieval": b_receipt,
        "query_expansion_effect": {"added_source_ids": added_ids, "dropped_source_ids": dropped_ids,
            "added_packet_count": len(added_ids), "packet_count_before": len(before_ids),
            "packet_count_after": len(after_ids)},
        "step01": {"runtime_status": requirements.runtime_status,
            "interpretation_status": requirements.interpretation_status,
            "requirement_count": sum(len(getattr(requirements, name)) for name in (
                "facts", "relations", "numerical_requirements", "operations", "comparisons", "scopes",
                "table_requirements", "source_roles")), "typed_output_sha256": sha(requirements.as_dict()),
            "downstream": ["native retrieval query expansion", "STEP02 EvidenceChainAssembler", "STEP03 controller", "STEP04"]},
        "step02": {"processing_outcome": coverage.processing_outcome.value,
            "assessment": coverage.assessment.value, "route_for_step3": coverage.route_for_step3.value,
            "assessor_calls": list(getattr(getattr(assessor, "complete", assessor), "calls", ())),
            "per_requirement": step2_rows},
        "step03": {"execution_status": recovery.execution_status.value,
            "stop_reason": recovery.stop_reason, "recovery_query_count": recovery.recovery_query_count,
            "retrieval_operations": recovery.retrieval_operations, "physical_requests": recovery.physical_requests,
            "initial_evidence_ids": list(recovery.initial_evidence_ids),
            "recovered_evidence_ids": list(recovery.recovered_evidence_ids),
            "recovered_packet_provenance": [{"id": item.packet.id,
                "doc_id": item.packet.doc_id, "page": item.packet.page,
                "source_sha256": item.packet.source_sha256,
                "packet_sha256": hashlib.sha256(item.packet.text.encode()).hexdigest(),
                "source_identity_verified": item.source_identity_verified}
                for item in recovery.recovered_evidence],
            "rejected_evidence": list(recovery.nodes_rejected), "requirements": recovery_rows,
            "round_traces": recovery.as_dict().get("rounds", []),
            "typed_report_sha256": sha(recovery.as_dict())},
        "step03_integrity_checks": {
            "schema_version": recovery.schema_version,
            "question_sha256_matches": recovery.question_sha256 == requirements.question_sha256,
            "requirements_status_matches": recovery.requirements_status == requirements.interpretation_status,
            "initial_coverage_is_typed": isinstance(recovery.initial_coverage, EvidenceCoverageDiagnostics),
            "final_coverage_is_typed": isinstance(recovery.final_coverage, EvidenceCoverageDiagnostics),
            "recovered_packets_are_typed": isinstance(recovery.recovered_evidence, tuple) and all(
                isinstance(item, KohakuEvidence) for item in recovery.recovered_evidence),
            "execution_status": recovery.execution_status.value,
            "step2_identity_matches_initial_coverage": recovery.initial_coverage == coverage,
            "initial_evidence_ids_match": tuple(item.packet.id for item in bot.last_kohaku_evidence) == recovery.initial_evidence_ids,
            "recovered_ids_match_packets": tuple(item.packet.id for item in recovery.recovered_evidence) == recovery.recovered_evidence_ids,
            "recovered_ids_unique": len(set(recovery.recovered_evidence_ids)) == len(recovery.recovered_evidence_ids),
            "recovered_ids_disjoint_from_initial": not (set(recovery.recovered_evidence_ids) & set(recovery.initial_evidence_ids)),
            "recovered_characters_match": recovery.recovered_characters == sum(len(item.packet.text) for item in recovery.recovered_evidence),
            "initial_characters_match": recovery.initial_characters == sum(len(item.packet.text) for item in bot.last_kohaku_evidence),
            "final_characters_add": recovery.final_characters == recovery.initial_characters + recovery.recovered_characters,
            "operation_accounting_complete": recovery.operation_count_complete,
            "physical_accounting_complete": recovery.physical_request_count_complete,
            "source_coverage_progress": [row.progress.source_coverage_count for row in recovery.rounds],
            "semantic_resolution_progress": [row.progress.semantic_resolution_count for row in recovery.rounds],
            "provenance_covers_recovered_ids": set(recovery.recovered_evidence_ids) <= {
                entry.get("evidence_id") for row in recovery.rounds for entry in row.node_provenance
                if entry.get("round") == row.round_index and entry.get("channel") in ("local", "index")},
            "limits": {"rounds": len(recovery.rounds), "queries": recovery.recovery_query_count,
                "operations": recovery.retrieval_operations, "physical": recovery.physical_requests,
                "pages": recovery.page_lookups, "hierarchy": recovery.hierarchy_node_lookups,
                "recovered_packets": len(recovery.recovered_evidence),
                "initial_packets": len(bot.last_kohaku_evidence),
                "initial_characters": recovery.initial_characters,
                "final_characters": recovery.final_characters,
                "recovered_characters": recovery.recovered_characters}},
        "step04": {"typed_recovery_identity_preserved": bot.last_evidence_gap_recovery_report is recovery,
            "view_available": view is not None, "view_reason": view_reason,
            "claim_ready": ready, "readiness_reason": readiness_reason,
            "prepared_navigation_groups": [] if view is None else [{"chain_id": group[0],
                "requirement_ids": list(group[1]), "anchor_ids": [anchor.evidence_id for anchor in group[3]]}
                for group in view.groups],
            "prepared_candidate_packet_ids": [] if view is None else [item.packet.id
                for item in view.original + view.recovered],
            "target_chain_id": target_chain_id, "proof_completion_calls": len(proof_calls),
            "proof_model_prompt_dispatched": False, "final_submission": final["submission"],
            "model_visible_packet_ids": [],
            "model_visible_prompt_sha256": None,
            "candidate_source_packet_ids_not_dispatched": [item.packet.id for item in bot.last_kohaku_evidence]},
        "runtime": {"semantic_assessor_possible_call_bound": protocol_b["semantic_runtime"]["assessor"]["max_calls"],
            "actual_assessor_calls": len(getattr(getattr(assessor, "complete", assessor), "calls", ())),
            "native_query_count_A": len(native_queries), "native_query_count_B": len(b_trace["queries"]),
            "query_expansion_extra_provider_calls": 0, "native_chat_or_proof_calls": 0,
            "max_prompt_bytes": protocol_b["limits"]["max_request_bytes"],
            "max_context_tokens": protocol_b["limits"]["context_tokens"],
            "max_output_tokens_per_native_request": protocol_b["limits"]["max_output_tokens"]},
        "configuration_fingerprints": {"source_index_model_policy_same": True,
            "index_sha256": index_sha_before, "model": protocol_b["limits"]["model"],
            "A_expansion": False, "B_expansion": True}}
    save(OUT / "machine_receipts.json", machine)
    print(json.dumps({"status": "OFFLINE_PARTIAL_ORCHESTRATION_COMPLETE",
        "question_sha256": question_sha, "A_packets": len(before_ids), "B_packets": len(after_ids),
        "B_added_packets": len(added_ids), "coverage": coverage.assessment.value,
        "step3_queries": recovery.recovery_query_count, "claim_ready": ready,
        "provider_dispatch_count": budget.dispatch_attempts, "receipt": str(OUT / "machine_receipts.json")}, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
