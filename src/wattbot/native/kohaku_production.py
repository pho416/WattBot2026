"""One native Kohaku pipeline with an explicitly measured optional answer head."""
from __future__ import annotations

import asyncio
from dataclasses import asdict, replace
from decimal import Decimal
from functools import partial
from pathlib import Path
import re
import time

from wattbot.common import digest, file_hash
from wattbot.generation.api_budget import validate_replay_response
from wattbot.submission.serialization import serialize_runtime_answer
from wattbot.contracts import ContractError, EvidenceError
from wattbot.corpus.store import Corpus
from wattbot.grounding.scientific import refine, native_packets
from wattbot.native.scientific_run import ProofCompletion, read
from wattbot.grounding.scientific_policy import preserve_categorical_scope


def _rank_table_page_candidates(page_keys, evidence, requirements, question, targets):
    """Prioritize retained source pages matching the whole table need.

    This ranks only which already-authenticated PDF page to inspect under the
    existing two-page recovery bound. Literal question entities, typed metric
    phrases, and table cues are navigation signals; none establishes support.
    """
    evidence_by_page = {}
    for item in evidence:
        key = (item.packet.doc_id, item.packet.page)
        if key[1] > 0:
            evidence_by_page.setdefault(key, []).append(item.packet.text)

    target_ids = {identifier for target in targets for identifier in target.entity_ids}
    relevant_entity_ids = set(target_ids)
    for operation in requirements.operations:
        if len(operation.operand_ids) > 1 and any(
                number.id in operation.operand_ids and number.about_entity_id in target_ids
                for number in requirements.numerical_requirements):
            relevant_entity_ids.update(number.about_entity_id for number in requirements.numerical_requirements
                if number.id in operation.operand_ids and number.about_entity_id)
    for comparison in requirements.comparisons:
        linked_ids = {comparison.left_requirement_id, comparison.right_requirement_id}
        if any(number.id in linked_ids and number.about_entity_id in target_ids
               for number in requirements.numerical_requirements):
            relevant_entity_ids.update(number.about_entity_id for number in requirements.numerical_requirements
                if number.id in linked_ids and number.about_entity_id)
    relevant_mentions = tuple(entity.mention for entity in requirements.entities
        if entity.id in relevant_entity_ids and entity.mention and
        entity.mention.casefold() in question.question.casefold())
    if not relevant_mentions:
        relevant_mentions = tuple(entity.mention for entity in requirements.entities
            if entity.identity_status in {"exact_mention", "alias_candidate"} and entity.mention and
            entity.mention.casefold() in question.question.casefold())

    metric_phrases = [number.measure for number in requirements.numerical_requirements
        if number.required and number.role in {"operand", "comparison_member"} and
        (number.about_entity_id in relevant_entity_ids or not relevant_entity_ids)]
    for target in targets:
        table = next((row for row in requirements.table_requirements if row.id == target.requirement_id), None)
        if table is not None:
            metric_phrases.extend((table.row_role, table.column_role, table.value_role))
    metric_tokens = {token for phrase in metric_phrases for token in re.findall(r"[a-z0-9]+", phrase.casefold())
        if len(token) > 2 and token not in {"the", "for", "from", "with", "and", "value", "reported"}}

    def score(key):
        text = " ".join(evidence_by_page.get(key, ()))
        folded = text.casefold()
        entity_matches = sum(1 for mention in relevant_mentions if mention.casefold() in folded)
        tokens = set(re.findall(r"[a-z0-9]+", folded))
        metric_matches = len(metric_tokens & tokens)
        table_cue = int("table" in folded or "|" in text)
        return (entity_matches, metric_matches, table_cue)

    order = {key: index for index, key in enumerate(page_keys)}
    return sorted(page_keys, key=lambda key: (*(-value for value in score(key)), order[key]))


class NativeBudget:
    """Bound native planner/synthesis calls and resume exact completed requests."""

    def __init__(self, budget, tag):
        self.budget, self.tag = budget, tag
        self.question_id = None
        self.count = 0
        self.calls = []

    def begin(self, question_id):
        self.question_id, self.count, self.calls = question_id, 0, []

    def call(self, candidate, question_id, limits, kwargs, *, pricing_verified=False):
        if self.question_id is None or candidate != 'kohaku_source_native':
            raise ContractError('Native question/candidate boundary changed')
        self.count += 1
        if self.count > 2:
            raise ContractError('Native planner/synthesis physical attempt bound exceeded')
        kwargs = dict(kwargs, provider={'max_price': {'request': '0'}})
        body, _ = limits.request(kwargs)
        previous = [entry for entry in self.budget._read()['entries'] if
                    entry['candidate'] == self.tag and entry['question_id'] == self.question_id]
        if len(previous) > 2 or any(entry['status'] != 'completed' for entry in previous):
            raise ContractError('Uncertain native charge; no automatic retry')
        replay = self.count <= len(previous)
        if replay:
            entry = previous[self.count - 1]
            if (entry['request_hash'] != digest(body) or digest(read(self.budget.directory /
                    f'request-{entry["number"]:04d}.json')) != entry['request_hash']):
                raise ContractError('Native replay request changed; no duplicate charge')
            response = read(self.budget.directory / f'response-{entry["number"]:04d}.json')
            validate_replay_response(entry, response)
        else:
            response = self.budget.call(self.tag, self.question_id, limits, kwargs,
                                       pricing_verified=pricing_verified)
            entry = self.budget._read()['entries'][-1]
            if entry['request_hash'] != digest(body):
                raise ContractError('Unexpected concurrent native writer')
        self.calls.append({'number': entry['number'], 'response_id': response['id'],
            'request_hash': entry['request_hash'], 'replayed': replay,
            'actual_dollars': entry['actual_cost'], 'api_seconds': entry['seconds'],
            'provider': response.get('provider'), 'model': response.get('model')})
        return response


def selected_head(policy_path):
    policy = read(policy_path)
    if policy.get('primary_backbone') != 'kohaku_source_native':
        raise ContractError('This production path requires the selected native Kohaku backbone')
    head = policy.get('answer_head', 'native')
    if head not in {'native', 'source_bound_scientific'}:
        raise ContractError('Unknown production answer head')
    if head == 'source_bound_scientific':
        if (policy.get('retention_correctness_gate') is not True or
                policy.get('source_review_passed') is not True or
                not policy.get('evaluation_path') or not policy.get('source_hashes')):
            raise ContractError('Scientific head requires measured retention and source review')
        if file_hash(Path(policy['evaluation_path'])) != policy.get('evaluation_sha256'):
            raise ContractError('Selection evaluation receipt changed')
        evaluation = read(Path(policy['evaluation_path']))
        if evaluation.get('retention_correctness_gate') is not True:
            raise ContractError('A regressing scientific head cannot be promoted')
        if any(file_hash(Path(path)) != sha for path, sha in policy['source_hashes'].items()):
            raise ContractError('Selected scientific source changed; revalidate before promotion')
    return head


class KohakuWattBot:
    """Keep native hierarchy, planner, reranking, expansion and synthesis intact."""

    def __init__(self, root, reference, index, budget, limits, policy_path, *,
                 native_tag='kohaku_production_native', scientific_tag='kohaku_production_scientific',
                 diagnostics=None, requirement_planner=None, semantic_relation_assessor=None,
                 evidence_gap_recovery_controller=None, evidence_gap_retriever=None,
                 evidence_gap_local_recoverer=None):
        self.root, self.reference, self.index = root, reference, index
        self.budget, self.limits = budget, limits
        self.diagnostics = diagnostics
        self.head = selected_head(policy_path)
        policy = read(policy_path)
        self.evidence_selection = policy.get('evidence_complete_selection', False)
        self.source_span_selection = policy.get('source_span_selection', False)
        self.evidence_ordering = policy.get('evidence_ordering', False)
        if type(self.evidence_ordering) is not bool:
            raise ContractError('Evidence ordering requires an explicit Boolean policy')
        if self.evidence_ordering and self.head != 'source_bound_scientific':
            raise ContractError('Evidence ordering requires the source-bound proof stage')
        self.question_requirement_planning = policy.get('question_requirement_planning', False)
        if type(self.question_requirement_planning) is not bool:
            raise ContractError('Question requirement planning requires an explicit Boolean policy')
        self.step1_native_query_expansion_enabled = policy.get('step1_native_query_expansion_enabled', False)
        if type(self.step1_native_query_expansion_enabled) is not bool:
            raise ContractError('Step 1 native query expansion requires an explicit Boolean policy')
        if self.step1_native_query_expansion_enabled and (
                policy.get('controlled_experiment') is not True or
                not self.question_requirement_planning):
            raise ContractError('Step 1 native query expansion requires a controlled profile with Step 1 enabled')
        self.requirement_planner = requirement_planner
        self.last_question_requirements = None
        self.semantic_evidence_chains_enabled = policy.get('semantic_evidence_chains_enabled', False)
        if type(self.semantic_evidence_chains_enabled) is not bool:
            raise ContractError('Semantic evidence chains require an explicit Boolean policy')
        if self.semantic_evidence_chains_enabled and policy.get('controlled_experiment') is not True:
            raise ContractError('Semantic evidence chains require an explicit controlled-experiment profile')
        self.optional_semantic_recovery_enabled = policy.get('optional_semantic_recovery_enabled', False)
        if type(self.optional_semantic_recovery_enabled) is not bool:
            raise ContractError('Optional semantic recovery requires an explicit Boolean policy')
        self.semantic_candidate_serializer = policy.get('semantic_candidate_serializer',
            self.optional_semantic_recovery_enabled)
        if type(self.semantic_candidate_serializer) is not bool:
            raise ContractError('Semantic-candidate serialization requires an explicit Boolean policy')
        if self.semantic_candidate_serializer and (policy.get('controlled_experiment') is not True or
                self.head != 'source_bound_scientific'):
            raise ContractError('Semantic-candidate serialization requires a controlled source-bound profile')
        if self.optional_semantic_recovery_enabled and (
                policy.get('controlled_experiment') is not True or
                policy.get('semantic_architecture_version') != 'baseline_first_optional_recovery_v2' or
                not self.question_requirement_planning or not self.semantic_evidence_chains_enabled or
                not policy.get('evidence_gap_recovery_enabled') or policy.get('semantic_proof_integration_enabled', False)):
            raise ContractError('Baseline-first optional recovery profile is incomplete or has a semantic veto enabled')
        self.native_first_proof_on_abstention_enabled = policy.get('native_first_proof_on_abstention_enabled', False)
        if type(self.native_first_proof_on_abstention_enabled) is not bool:
            raise ContractError('Native-first proof routing requires an explicit Boolean policy')
        if self.native_first_proof_on_abstention_enabled and (
                policy.get('controlled_experiment') is not True or self.head != 'source_bound_scientific' or
                not policy.get('reject_native_fallback') or self.optional_semantic_recovery_enabled or
                policy.get('semantic_evidence_chains_enabled', False) or
                policy.get('semantic_proof_integration_enabled', False) or
                policy.get('evidence_gap_recovery_enabled', False) or
                policy.get('features', {}).get('source_operand_verification', False)):
            raise ContractError('Native-first proof routing requires isolated proof validation with semantic recovery and operand verifier disabled')
        self.native_evidence_context_version = policy.get('native_evidence_context_version', 'baseline')
        self.native_question_prompt_version = policy.get('native_question_prompt_version', 'baseline')
        self.native_answer_contract_version = policy.get('native_answer_contract_version', 'baseline')
        promoted_manifest = policy.get('answer_contract_promotion_manifest_sha256')
        promoted_answer_contract = False
        if promoted_manifest is not None:
            manifest_path = (Path(self.root) / 'outputs/research/stage9_answer_contract_repair' /
                'FROZEN_CHALLENGER.json')
            if (policy.get('profile') != 'candidate' or not manifest_path.is_file() or
                    file_hash(manifest_path) != promoted_manifest or
                    policy.get('native_question_prompt_version') != 'answer_contract_clarity_v1' or
                    policy.get('native_answer_contract_version') != 'clarity_boolean_v1'):
                raise ContractError('Promoted Stage 9 answer contract is not bound to its frozen manifest')
            promoted_answer_contract = True
        answer_contract_profile = (policy.get('profile') == 'answer_contract_candidate' or
            promoted_answer_contract)
        if (self.native_evidence_context_version not in {'baseline', 'source_locators_v1'} or
                self.native_question_prompt_version not in {'baseline', 'answer_slot_alignment_v1',
                                                            'answer_contract_clarity_v1'} or
                self.native_answer_contract_version not in {'baseline', 'clarity_boolean_v1'} or
                ((self.native_question_prompt_version == 'answer_contract_clarity_v1' or
                  self.native_answer_contract_version == 'clarity_boolean_v1') and not answer_contract_profile) or
                ((self.native_evidence_context_version != 'baseline' or
                  self.native_question_prompt_version == 'answer_slot_alignment_v1') and
                 not self.native_first_proof_on_abstention_enabled)):
            raise ContractError('Native prompt/output contract variants require their isolated opt-in profile')
        self.scientific_call_limit = 2 + (1 if self.optional_semantic_recovery_enabled else 0)
        self.semantic_proof_integration_enabled = policy.get('semantic_proof_integration_enabled', False)
        if type(self.semantic_proof_integration_enabled) is not bool:
            raise ContractError('Semantic proof integration requires an explicit Boolean policy')
        if self.semantic_proof_integration_enabled and (
                policy.get('controlled_experiment') is not True or
                self.head != 'source_bound_scientific' or
                not self.question_requirement_planning or
                not self.semantic_evidence_chains_enabled):
            raise ContractError('Semantic proof integration requires a controlled source-bound Step 1/2 profile')
        self.evidence_gap_recovery_enabled = policy.get('evidence_gap_recovery_enabled', False)
        if type(self.evidence_gap_recovery_enabled) is not bool:
            raise ContractError('Evidence gap recovery requires an explicit Boolean policy')
        if self.evidence_gap_recovery_enabled and (
                policy.get('controlled_experiment') is not True or
                not self.question_requirement_planning or
                not self.semantic_evidence_chains_enabled):
            raise ContractError('Evidence gap recovery requires a controlled profile with Step 1 and Step 2 enabled')
        if self.evidence_gap_recovery_enabled:
            from wattbot.evidence.gap_recovery import EvidenceGapRecoveryController
            from wattbot.evidence.chains import EvidenceChainAssembler
            self.evidence_gap_recovery_controller = (evidence_gap_recovery_controller or
                EvidenceGapRecoveryController(assembler=EvidenceChainAssembler(
                    semantic_assessor=semantic_relation_assessor)))
        else:
            self.evidence_gap_recovery_controller = None
        self.evidence_gap_retriever = evidence_gap_retriever
        self.evidence_gap_local_recoverer = evidence_gap_local_recoverer
        self.last_semantic_evidence_coverage = None
        self.last_kohaku_evidence = ()
        self.last_evidence_gap_recovery_report = None
        self.last_semantic_proof_receipt = None
        # Injected adapter only. There is no default model client or network call.
        self.semantic_relation_assessor = semantic_relation_assessor
        self.question_page_recovery = policy.get('question_page_recovery', False)
        self.scope_operand_selection = policy.get('scope_operand_selection', False)
        self.operand_query_fallback = policy.get('operand_query_fallback', False)
        self.source_operand_verification = policy.get('source_operand_verification', False)
        self.reject_native_fallback = policy.get('reject_native_fallback', self.source_operand_verification)
        if type(self.reject_native_fallback) is not bool:
            raise ContractError('Native fallback rejection requires an explicit Boolean policy')
        if self.reject_native_fallback and (self.head != 'source_bound_scientific' or
                not self.source_span_selection):
            raise ContractError('Rejecting native fallback requires source-bound proof evaluation')
        self.preserve_categorical_scope_fallback = policy.get('preserve_categorical_scope_fallback', True)
        if type(self.preserve_categorical_scope_fallback) is not bool:
            raise ContractError('Categorical scope fallback requires an explicit Boolean policy')
        if not self.preserve_categorical_scope_fallback and (
                policy.get('controlled_experiment') is not True or
                self.head != 'source_bound_scientific' or not self.reject_native_fallback):
            raise ContractError('Disabling categorical scope fallback requires an isolated fail-closed proof profile')
        self.answer_serialization_mode = policy.get('answer_serialization_mode', 'profile_default')
        if (not isinstance(self.answer_serialization_mode, str) or
                self.answer_serialization_mode not in {'profile_default', 'proof_answer_value'} or
                (self.answer_serialization_mode == 'proof_answer_value' and (
                    policy.get('controlled_experiment') is not True or
                    self.head != 'source_bound_scientific' or not self.reject_native_fallback or
                    self.semantic_candidate_serializer or self.optional_semantic_recovery_enabled))):
            raise ContractError('Proof answer-value preservation requires an isolated fail-closed experimental profile')
        self.table_geometry_adapter = policy.get('table_geometry_adapter', False)
        if type(self.table_geometry_adapter) is not bool:
            raise ContractError('Table geometry adapter requires an explicit Boolean policy')
        if self.table_geometry_adapter and (policy.get('controlled_experiment') is not True or
                not self.source_operand_verification or not self.operand_query_fallback):
            raise ContractError('Table geometry adapter requires controlled A/source-bound operand verification')
        if type(self.source_operand_verification) is not bool:
            raise ContractError('Source operand verification requires an explicit Boolean policy')
        if self.source_operand_verification and (policy.get('controlled_experiment') is not True or
                not self.operand_query_fallback or not self.source_span_selection or self.scope_operand_selection):
            raise ContractError('Source operand verification requires controlled A/source-span evidence with C OFF')
        if type(self.operand_query_fallback) is not bool:
            raise ContractError('Operand query fallback requires an explicit Boolean policy')
        if self.operand_query_fallback and (policy.get('controlled_experiment') is not True or
                not self.question_page_recovery):
            raise ContractError('Operand query fallback requires a controlled page recovery experiment')
        if type(self.scope_operand_selection) is not bool:
            raise ContractError('Scope operand selection requires an explicit Boolean policy')
        if self.scope_operand_selection and (policy.get('controlled_experiment') is not True or not self.question_page_recovery):
            raise ContractError('Scope operand selection requires a controlled page recovery experiment')
        if type(self.question_page_recovery) is not bool:
            raise ContractError('Question page recovery requires an explicit Boolean policy')
        if self.question_page_recovery and (policy.get('controlled_experiment') is not True or
                self.head != 'source_bound_scientific' or
                not (self.evidence_selection or self.source_span_selection)):
            raise ContractError('Question page recovery requires a controlled source-selection experiment')
        if type(self.source_span_selection) is not bool:
            raise ContractError('Source span selection requires an explicit Boolean policy')
        if type(self.evidence_selection) is not bool:
            raise ContractError('Evidence-complete selection requires an explicit Boolean policy')
        if (self.evidence_selection or self.source_span_selection) and self.head != 'source_bound_scientific':
            raise ContractError('Evidence selection requires the source-bound scientific head')
        if self.source_span_selection and not policy.get('controlled_experiment'):
            evaluation_path = policy.get('source_span_evaluation_path')
            if not evaluation_path or file_hash(Path(evaluation_path)) != policy.get('source_span_evaluation_sha256'):
                raise ContractError('Source span selection requires its own measured retention receipt')
            if not read(Path(evaluation_path)).get('retention_correctness_gate'):
                raise ContractError('Unmeasured or regressing source span selection cannot be promoted')
        if self.evidence_selection and not policy.get('controlled_experiment'):
            evaluation_path = policy.get('selection_evaluation_path')
            if not evaluation_path or file_hash(Path(evaluation_path)) != policy.get('selection_evaluation_sha256'):
                raise ContractError('Evidence selection requires its own measured retention receipt')
            evaluation = read(Path(evaluation_path))
            if not evaluation.get('retention_correctness_gate'):
                raise ContractError('Unmeasured or regressing evidence selection cannot be promoted')
        self.native_budget = NativeBudget(budget, native_tag)
        self.scientific_tag = scientific_tag
        self.corpus = Corpus.load(root) if self.head != 'native' else None
        self.module = self.pipeline = None
        self._answer_lock = asyncio.Lock()
        self._table_cache = {}

    async def refine_native(self, question, native, *, complete=None, max_attempts=2, call_offset=0,
                            extra_evidence=()):
        if self.diagnostics is not None and self.diagnostics.question_id != question.id:
            self.diagnostics.begin(question)
        if getattr(self, 'semantic_proof_integration_enabled', False):
            from wattbot.evidence.semantic_navigation import claim_chain_readiness, prepare_view
            try:
                view, view_reason = prepare_view(question, self.last_question_requirements,
                    self.last_semantic_evidence_coverage, tuple(self.last_kohaku_evidence or ()),
                    self.last_evidence_gap_recovery_report)
                ready, readiness_reason, target_chain_id = claim_chain_readiness(
                    self.last_question_requirements, view)
            except (AttributeError, TypeError, ValueError, KeyError, ContractError) as exc:
                view, view_reason = None, 'INVALID_STEP4_CONTEXT:' + type(exc).__name__
                ready, readiness_reason, target_chain_id = False, 'INVALID_STEP4_CONTEXT', None
            self.last_semantic_proof_receipt = {'schema_version': 1, 'non_authoritative': True,
                'status': 'eligible' if ready else 'skipped', 'reason': readiness_reason,
                'view_reason': view_reason, 'requested_claim_chain_id': target_chain_id}
            if not ready:
                from wattbot.contracts import SubmissionAnswer
                refused = dict(native)
                refused['status'] = 'abstain'
                refused['submission'] = asdict(SubmissionAnswer(question.id, 'is_blank',
                    question.answer_unit, 'is_blank',
                    'Insufficient authenticated evidence for the requested claim; scientific proof generation was not attempted.'))
                refused['proof_attempts'] = []
                refused['semantic_proof_readiness'] = dict(self.last_semantic_proof_receipt)
                return refused, []
        if complete is None:
            complete = ProofCompletion(self.budget, self.limits, self.scientific_tag, question.id,
                max_calls=getattr(self, 'scientific_call_limit', 2), call_offset=call_offset)
        options = {}
        if self.evidence_selection or self.source_span_selection:
            from wattbot.native.kohaku_recovery import recover_incomplete
            loop = asyncio.get_running_loop()
            def recover(raw, packets, issues):
                if self.pipeline is None:
                    from wattbot.native.kohaku_live import pipeline
                    self.module, self.pipeline = pipeline(self.root, self.reference, self.index,
                        self.native_budget, replace(self.limits, max_output_tokens=4096), question.id)
                if self.diagnostics is not None:
                    self.pipeline = self.diagnostics.attach(self.pipeline)
                recovery_options = {}
                if self.question_page_recovery:
                    def request_check(prompt):
                        self.limits.request({'model': self.limits.model, 'messages': [
                            {'role': 'system', 'content': options['system']}, {'role': 'user', 'content': prompt}],
                            'temperature': 0, 'max_tokens': self.limits.max_output_tokens,
                            'response_format': {'type': 'json_object'}, 'provider': {'max_price': {'request': '0'}}})
                    recovery_options = {'question_page_recovery': True,
                        'prompt_builder': partial(options['prompt_builder'], issues=issues),
                        'request_check': request_check}
                    if self.scope_operand_selection:
                        recovery_options['scope_operand_selection'] = True
                    if self.operand_query_fallback:
                        recovery_options['operand_query_fallback'] = True
                extra, trace = asyncio.run_coroutine_threadsafe(
                    recover_incomplete(self.pipeline, question, self.corpus, raw,
                                       packets, issues, self._table_cache, **recovery_options), loop).result()
                if self.table_geometry_adapter:
                    from wattbot.native.kohaku_recovery import recover_geometry_tables, pack_recovery
                    geometry, receipt = recover_geometry_tables(question, self.corpus, packets + extra,
                        self._table_cache, prompt_builder=options['prompt_builder'],
                        request_check=recovery_options.get('request_check'),
                        preferred_pages={(item['doc_id'], item['page']) for item in trace.get('evidence', [])})
                    recovery_candidates = extra
                    extra, packing = pack_recovery(question, packets, geometry + extra,
                        prompt_builder=recovery_options.get('prompt_builder', options['prompt_builder']),
                        request_check=recovery_options.get('request_check'))
                    receipt.update(packing)
                    receipt['selected_ids'] = [p.id for p in geometry if p in extra]
                    receipt['superseded_navigation_ids'] = [p['id'] for p in packing['rejected_packets']
                        if any(candidate.id == p['id'] and re.fullmatch(r'\s*Page\s+\d+\s*', candidate.text)
                               for candidate in recovery_candidates)]
                    trace['table_geometry_adapter'] = receipt
                return extra, trace
            if self.evidence_selection:
                from wattbot.evidence.selection import SELECTION_SYSTEM, evaluate_selection, selection_prompt
                options = {'system': SELECTION_SYSTEM, 'proof_evaluator': evaluate_selection,
                           'prompt_builder': partial(selection_prompt, self.root), 'recover_proof': recover}
            else:
                from wattbot.retrieval.source_selection import SPAN_SYSTEM, evaluate_source_bound, source_prompt
                options = {'system': SPAN_SYSTEM, 'proof_evaluator': partial(evaluate_source_bound, self.root),
                           'prompt_builder': partial(source_prompt, self.root), 'recover_proof': recover}
        if self.evidence_ordering:
            from wattbot.evidence.ordering import ordered_prompt
            base_prompt_builder = options.get('prompt_builder')
            if base_prompt_builder is None:
                from wattbot.grounding.scientific import proof_prompt
                base_prompt_builder = proof_prompt
            def ordered_prompt_builder(question, packets, issues=(), _builder=base_prompt_builder):
                return ordered_prompt(question, packets, _builder,
                    enabled=True, issues=issues, diagnostics=self.diagnostics)
            options['prompt_builder'] = ordered_prompt_builder
        if self.source_operand_verification:
            from wattbot.grounding.operand_verification import verify_operand_bindings
            evaluator = options['proof_evaluator']
            def verified_proof(raw, question, packets):
                proof = evaluator(raw, question, packets)
                if proof is not None:
                    proof['operand_binding_verification'] = verify_operand_bindings(question, proof, packets)
                return proof
            options['proof_evaluator'] = verified_proof
        options['reject_native_fallback'] = self.reject_native_fallback
        packets = native_packets(native, self.corpus)
        if extra_evidence:
            from wattbot.evidence.chains import KohakuEvidence, ProcessingOutcome, _validate_evidence
            if (not isinstance(extra_evidence, tuple) or
                    any(not isinstance(item, KohakuEvidence) for item in extra_evidence)):
                raise ContractError('Enhanced retry requires typed authenticated evidence packets')
            validation, reason = _validate_evidence(extra_evidence)
            if validation != ProcessingOutcome.SUCCESS:
                raise ContractError('Enhanced retry evidence failed source validation: ' + reason)
            existing = {packet.id for packet in packets}
            for item in extra_evidence:
                document = self.corpus.documents.get(item.packet.doc_id, {})
                if document.get('source_sha256') != item.packet.source_sha256:
                    raise ContractError('Enhanced retry evidence source hash differs from canonical corpus')
                if item.packet.id not in existing:
                    packets.append(item.packet)
                    existing.add(item.packet.id)
        if getattr(self, 'semantic_proof_integration_enabled', False):
            from wattbot.evidence.semantic_navigation import append_navigation, packet_binding, prepare_view, validate_proof_target_anchors
            try:
                view, reason = prepare_view(question, self.last_question_requirements,
                    self.last_semantic_evidence_coverage, tuple(self.last_kohaku_evidence),
                    self.last_evidence_gap_recovery_report)
            except (AttributeError, TypeError, ValueError, KeyError, ContractError) as exc:
                view, reason = None, 'INVALID_STEP4_CONTEXT:' + type(exc).__name__
            self.last_semantic_proof_receipt = {'schema_version': 1, 'non_authoritative': True,
                'status': 'eligible' if view is not None else 'skipped', 'reason': reason}
            if view is not None:
                self.last_semantic_proof_receipt['warnings'] = list(view.warnings[:16])
                self.last_semantic_proof_receipt['eligible_chain_ids'] = [group[0] for group in view.groups]
                # A recovered node enters the actual proof packet list only when
                # a complete supported chain needs it and its source identity is
                # bound to the same loaded corpus as the original native record.
                needed = {anchor.evidence_id for _, _, _, anchors in view.groups for anchor in anchors}
                present = {packet.id for packet in packets}
                for item in view.recovered:
                    packet = item.packet
                    document = self.corpus.documents.get(packet.doc_id, {})
                    if (packet.id in needed and packet.id not in present and
                            document.get('source_sha256') == packet.source_sha256):
                        packets.append(packet)
                        present.add(packet.id)
                base_builder = options.get('prompt_builder')
                if base_builder is None:
                    from wattbot.grounding.scientific import proof_prompt
                    base_builder = proof_prompt
                from wattbot.grounding.scientific import SYSTEM
                proof_system = options.get('system', SYSTEM)
                recovered_ids = {item.packet.id for item in view.recovered}
                prompt_bindings = ()
                def semantic_prompt(q, actual_packets, issues=(), _builder=base_builder):
                    nonlocal prompt_bindings
                    original_prompt = _builder(q, actual_packets, issues)
                    prompt = append_navigation(q, actual_packets, original_prompt,
                        view, self.limits, proof_system)
                    import json
                    navigation = json.loads(prompt).get('semantic_evidence_navigation', {})
                    admitted = {anchor['proof_packet_id'] for anchor in
                        navigation.get('source_anchors', []) if anchor['origin'] == 'recovered'}
                    selected = [packet for packet in actual_packets
                        if packet.id not in recovered_ids or packet.id in admitted]
                    if len(selected) != len(actual_packets):
                        actual_packets[:] = selected
                        prompt = append_navigation(q, actual_packets, _builder(q, actual_packets, issues),
                            view, self.limits, proof_system)
                    prompt_bindings = tuple((packet.id, packet_binding(packet)) for packet in actual_packets)
                    return prompt
                semantic_base_evaluator = options.get('proof_evaluator')
                if semantic_base_evaluator is None:
                    from wattbot.grounding.scientific import evaluate_proof
                    semantic_base_evaluator = evaluate_proof
                def semantic_evaluator(raw, q, actual_packets, _evaluator=semantic_base_evaluator):
                    if tuple((packet.id, packet_binding(packet)) for packet in actual_packets) != prompt_bindings:
                        raise ContractError('Proof packets changed after model-visible source construction')
                    proof = _evaluator(raw, q, actual_packets)
                    if proof is not None:
                        validate_proof_target_anchors(proof, self.last_question_requirements, view)
                    return proof
                candidate_prompt = semantic_prompt(question, packets)
                if 'semantic_evidence_navigation' in candidate_prompt:
                    import json
                    included = json.loads(candidate_prompt)['semantic_evidence_navigation']['chains']
                    used_recovered = {anchor['proof_packet_id'] for anchor in
                        json.loads(candidate_prompt)['semantic_evidence_navigation']['source_anchors']
                        if anchor['origin'] == 'recovered'}
                    original_ids = {p.id for p in native_packets(native, self.corpus)}
                    packets = [p for p in packets if p.id in original_ids or p.id in used_recovered]
                    options['prompt_builder'] = semantic_prompt
                    options['proof_evaluator'] = semantic_evaluator
                    self.last_semantic_proof_receipt['status'] = 'applied'
                    self.last_semantic_proof_receipt['included_chain_ids'] = [group['chain_id'] for group in included]
                    self.last_semantic_proof_receipt['omitted_chain_ids'] = [group[0] for group in view.groups
                        if group[0] not in self.last_semantic_proof_receipt['included_chain_ids']]
                    self.last_semantic_proof_receipt['proof_packet_ids'] = [p.id for p in packets]
                else:
                    packets = native_packets(native, self.corpus)
                    self.last_semantic_proof_receipt['status'] = 'skipped'
                    self.last_semantic_proof_receipt['reason'] = 'NO_COMPLETE_CHAIN_FITS_PROOF_REQUEST'
        if self.diagnostics is not None:
            from wattbot.grounding.scientific import proof_prompt
            prompt_builder_to_trace = options.get('prompt_builder', proof_prompt)
            def traced_prompt(question, packets, issues=(), _builder=prompt_builder_to_trace):
                prompt = _builder(question, packets, issues)
                self.diagnostics.packed_prompt(question, packets, prompt)
                return prompt
            options['prompt_builder'] = traced_prompt
        try:
            result = await asyncio.to_thread(refine, question,
                native, packets, complete, max_attempts=max_attempts, **options)
        except EvidenceError as exc:
            exc.completion_calls = list(getattr(complete, 'calls', ()))
            raise
        if self.source_span_selection:
            from wattbot.retrieval.source_selection import plain_source_control
            result['raw_response_plain_contract_submission'] = plain_source_control(question, native, result)
        if self.preserve_categorical_scope_fallback:
            result = preserve_categorical_scope(result, native)
        if self.diagnostics is not None:
            self.diagnostics.record('scientific_result', facts=result.get('facts',[]),
                submission=result['submission'], recovery_trace=result.get('recovery_trace'),
                proof_attempts=result.get('proof_attempts',[]))
            self.diagnostics.commit()
        return result, complete.calls

    async def plan_question_requirements(self, question, *, metadata=None):
        """Run the budgeted question-only planner before native retrieval.

        Requirements do not rewrite Kohaku's native query planner. They are
        consumed by evidence coverage/recovery and optional Step 4 navigation.
        """
        if not self.question_requirement_planning:
            return None
        from wattbot.evidence.question_requirements import unresolved_requirements
        try:
            contract = await asyncio.to_thread(self.requirement_planner.plan, question, metadata)
        except Exception as exc:
            contract = unresolved_requirements(question, 'semantic_planner_adapter_failed', detail=type(exc).__name__)
        self.last_question_requirements = contract
        if self.diagnostics is not None:
            self.diagnostics.record('semantic_question_requirements',
                contract=contract.as_dict(), evidence_support_assessed=False)
        return contract

    async def assess_semantic_evidence(self, question, native, requirements):
        """Return typed Step 2 coverage and retain the exact canonical packets."""
        from wattbot.evidence.chains import EvidenceChainAssembler, ProcessingOutcome, EvidenceExtractionError, SourceAnchorInvalidError, canonical_kohaku_evidence, serialize_coverage_diagnostics, unassessed_coverage
        if requirements is None:
            kohaku_evidence = ()
            raw_candidate = native.get('evidence', []) if isinstance(native, dict) else []
            raw_items = raw_candidate if isinstance(raw_candidate, list) else []
            text_chars = sum(len(item.get('text', '')) for item in raw_items if isinstance(item, dict) and isinstance(item.get('text'), str))
            diagnostic = unassessed_coverage(question, None, ProcessingOutcome.REQUIREMENTS_UNAVAILABLE,
                'Step 1 question-requirement contract is unavailable; canonical evidence was not semantically assessed.',
                evidence_count=len(raw_items), packet_count=0, characters=text_chars)
        else:
            try:
                if self.corpus is None:
                    raise SourceAnchorInvalidError('Source-bound corpus is unavailable for hierarchy/source validation.')
                kohaku_evidence = canonical_kohaku_evidence(native, self.corpus)
            except SourceAnchorInvalidError as exc:
                kohaku_evidence = ()
                diagnostic = unassessed_coverage(question, requirements,
                    ProcessingOutcome.SOURCE_ANCHOR_INVALID,
                    f'Canonical Kohaku source anchor validation failed: {exc}')
            except EvidenceExtractionError as exc:
                kohaku_evidence = ()
                diagnostic = unassessed_coverage(question, requirements,
                    ProcessingOutcome.EXTRACTION_FAILED,
                    f'Canonical Kohaku evidence extraction failed: {exc}')
            except Exception as exc:
                kohaku_evidence = ()
                diagnostic = unassessed_coverage(question, requirements,
                    ProcessingOutcome.EXTRACTION_FAILED,
                    f'Canonical Kohaku evidence conversion failed: {type(exc).__name__}: {exc}')
            else:
                diagnostic = EvidenceChainAssembler(
                    semantic_assessor=self.semantic_relation_assessor).assemble(
                        question, requirements, kohaku_evidence)
        serialized = serialize_coverage_diagnostics(diagnostic)
        self.last_semantic_evidence_coverage = diagnostic
        self.last_kohaku_evidence = tuple(kohaku_evidence)
        if self.diagnostics is not None:
            self.diagnostics.record('semantic_evidence_chains', diagnostic=serialized,
                                    non_authoritative=True, proof_verifier_unchanged=True)
        return diagnostic

    async def assemble_semantic_evidence(self, question, native, requirements):
        """Compatibility interface returning the existing serialized receipt."""
        from wattbot.evidence.chains import serialize_coverage_diagnostics
        return serialize_coverage_diagnostics(
            await self.assess_semantic_evidence(question, native, requirements))

    async def _search_question_pages_before_assessment(self, question, native):
        """Add bounded authenticated hierarchy evidence before semantic gates.

        Step 4 recovery cannot discover evidence when proof readiness has already
        refused an incomplete chain. This opt-in search-only pass uses the
        existing question-page selector and native source hashes; it does not
        resolve requirements or confer support.
        """
        if not (self.question_page_recovery and self.semantic_evidence_chains_enabled and
                self.evidence_gap_recovery_enabled):
            return None
        if self.pipeline is None or self.corpus is None:
            raise ContractError('Question-page evidence search requires the canonical pipeline and corpus')
        from wattbot.evidence.chains import canonical_kohaku_evidence
        from wattbot.native.kohaku_recovery import recover_question_pages
        from wattbot.grounding.scientific import proof_prompt

        native_rows = native.get('evidence', [])
        if not isinstance(native_rows, list):
            raise ContractError('Canonical native evidence must be a list before question-page search')
        before = canonical_kohaku_evidence(native, self.corpus)
        raw = {'missing': [item.mention for item in self.last_question_requirements.entities
                           if item.identity_status not in {'exact_mention'}]
                          if self.last_question_requirements is not None else []}
        added, trace = await recover_question_pages(self.pipeline, question, self.corpus, raw,
            [item.packet for item in before], prompt_builder=proof_prompt,
            scope_operand_selection=self.scope_operand_selection)
        existing = {item.packet.id for item in before}
        new_packets = [packet for packet in added if packet.id not in existing]
        if new_packets:
            for packet in new_packets:
                native_rows.append({'doc_id': packet.doc_id, 'node_id': packet.chunk_id,
                    'text': packet.text, 'page': packet.page,
                    'metadata': {'document_id': packet.doc_id, 'page': packet.page,
                                 'source_sha256': packet.source_sha256}})
            native['evidence'] = native_rows
            native['question_page_search'] = {
                'status': 'source_packets_added', 'selected_ids': [packet.id for packet in new_packets],
                'trace': trace, 'support_or_identity_promoted': False,
                'provider_requests': 0, 'index_rebuilt': False}
        else:
            native['question_page_search'] = {
                'status': 'no_new_source_packets', 'selected_ids': [], 'trace': trace,
                'support_or_identity_promoted': False, 'provider_requests': 0,
                'index_rebuilt': False}
        if self.diagnostics is not None:
            self.diagnostics.record('question_page_search_before_semantic_assessment',
                status=native['question_page_search']['status'], selected_ids=native['question_page_search']['selected_ids'],
                trace=trace, support_or_identity_promoted=False)
        return native['question_page_search']

    async def recover_evidence_gaps(self, question, requirements, native, coverage):
        """Return a typed Step 3 report for Step 4; never answer or verify."""
        from wattbot.evidence.gap_recovery import EvidenceGapRecoveryController, RecoveryBatch, RecoveryExecutionStatus
        from wattbot.evidence.chains import ProcessingOutcome, SourceAnchorInvalidError
        from wattbot.native.kohaku_recovery import recover_gap_queries

        if not self.evidence_gap_recovery_enabled:
            return None
        evidence = tuple(self.last_kohaku_evidence or ())

        async def canonical_retrieve(q, queries):
            if self.evidence_gap_retriever is not None:
                return await self.evidence_gap_retriever(q, queries)
            if self.pipeline is None or self.corpus is None:
                return RecoveryBatch(execution_status=RecoveryExecutionStatus.RETRIEVAL_ADAPTER_UNAVAILABLE,
                    error_class='MissingCanonicalPipeline', error_reason='Canonical Kohaku pipeline/corpus is unavailable.')
            return await recover_gap_queries(self.pipeline, q, self.corpus, queries,
                index_db=self.index / 'native.db', reference=self.reference)

        async def canonical_local(q, targets, current_evidence):
            if self.evidence_gap_local_recoverer is not None:
                return await self.evidence_gap_local_recoverer(q, targets, current_evidence)
            if self.corpus is None:
                return RecoveryBatch(execution_status=RecoveryExecutionStatus.SOURCE_DOCUMENT_UNAVAILABLE,
                    processing_outcome=ProcessingOutcome.SOURCE_ANCHOR_INVALID,
                    error_class='MissingCorpus', error_reason='Canonical source corpus is unavailable for local recovery.')
            from wattbot.evidence.chains import KohakuEvidence, SourceHierarchy, canonical_kohaku_evidence
            from wattbot.evidence.gap_recovery import _contains_exact
            by_packet = {item.packet.id: item for item in current_evidence}
            recovered, page_lookups, node_lookups = [], 0, 0
            receipts, page_errors, skipped_pages = [], [], []
            seen_pages = set()
            seen_nodes = set()
            try:
                for target in targets:
                    if target.channel.value == 'PAGE_TABLE':
                        anchors = [by_packet[identifier] for identifier in target.supporting_evidence_ids
                                   if identifier in by_packet]
                        if not anchors:
                            # Exact identity must be found in a retained source
                            # packet before a page can be selected.
                            anchors = [item for item in current_evidence
                                if any(mention and _contains_exact(item.packet.text, mention)
                                       for mention in target.exact_mentions)]
                        page_keys = list(dict.fromkeys((item.packet.doc_id, item.packet.page)
                            for item in anchors if item.packet.page > 0))
                        page_keys = _rank_table_page_candidates(
                            page_keys, current_evidence, requirements, question, targets)
                        for page_index, (doc_id, page) in enumerate(page_keys):
                            if (doc_id, page) in seen_pages:
                                continue
                            if page_lookups >= 2:
                                skipped_pages.extend({'doc_id': skipped_doc, 'page': skipped_page,
                                    'reason': 'LOCAL_PAGE_LOOKUP_LIMIT'}
                                    for skipped_doc, skipped_page in page_keys[page_index:]
                                    if (skipped_doc, skipped_page) not in seen_pages)
                                break
                            if doc_id not in self.corpus.documents:
                                return RecoveryBatch(processing_outcome=ProcessingOutcome.SOURCE_ANCHOR_INVALID,
                                    execution_status=RecoveryExecutionStatus.SOURCE_DOCUMENT_UNAVAILABLE,
                                    error_class='UnknownDocument', error_reason=f'No canonical document manifest for {doc_id}.',
                                    page_lookups=page_lookups)
                            seen_pages.add((doc_id, page)); page_lookups += 1
                            try:
                                packets = await asyncio.to_thread(self.corpus.recover_tables, doc_id, page,
                                                                  geometry_adapter=True)
                            except Exception as exc:
                                page_errors.append({'doc_id': doc_id, 'page': page,
                                    'error_class': type(exc).__name__, 'reason': str(exc)[:500]})
                                continue
                            expected_hash = self.corpus.documents[doc_id]['source_sha256']
                            for packet in packets:
                                if packet.doc_id != doc_id or packet.page != page or packet.source_sha256 != expected_hash:
                                    return RecoveryBatch(processing_outcome=ProcessingOutcome.SOURCE_ANCHOR_INVALID,
                                        execution_status=RecoveryExecutionStatus.SOURCE_ANCHOR_INVALID,
                                        error_class='RecoveredTableAnchorMismatch',
                                        error_reason='Recovered table document/page/hash differs from the canonical manifest.',
                                        page_lookups=page_lookups)
                                if packet.id not in seen_nodes:
                                    recovered.append(KohakuEvidence(packet, SourceHierarchy(), None, True,
                                        'recovered:page_table'))
                                    seen_nodes.add(packet.id)
                            receipts.append({'channel':'PAGE_TABLE','doc_id':doc_id,'page':page,
                                'source_sha256':expected_hash,'packet_ids':[packet.id for packet in packets]})
                    elif target.channel.value == 'HIERARCHY':
                        if self.pipeline is None:
                            return RecoveryBatch(execution_status=RecoveryExecutionStatus.RETRIEVAL_ADAPTER_UNAVAILABLE,
                                error_class='MissingKohakuStore', error_reason='Kohaku hierarchy store is unavailable.',
                                page_lookups=page_lookups, hierarchy_node_lookups=node_lookups)
                        store = self.pipeline.store
                        anchor_ids = target.supporting_evidence_ids
                        for evidence_id in anchor_ids:
                            source = by_packet.get(evidence_id)
                            if source is None:
                                continue
                            if source.packet.chunk_id in seen_nodes:
                                continue
                            if node_lookups + 2 > 24:
                                return RecoveryBatch(execution_status=RecoveryExecutionStatus.BUDGET_EXHAUSTED,
                                    error_class='HierarchyLookupLimit', error_reason='Local hierarchy node limit (24) exhausted.',
                                    page_lookups=page_lookups, hierarchy_node_lookups=node_lookups)
                            nodes = await store.get_context(source.packet.chunk_id, parent_depth=1, child_depth=0)
                            node_lookups += len(nodes)
                            rows = []
                            for node in nodes:
                                metadata = dict(node.metadata or {})
                                doc_id = metadata.get('document_id')
                                expected_hash = self.corpus.documents.get(doc_id, {}).get('source_sha256')
                                if doc_id != source.packet.doc_id or expected_hash != source.packet.source_sha256:
                                    return RecoveryBatch(processing_outcome=ProcessingOutcome.SOURCE_ANCHOR_INVALID,
                                        execution_status=RecoveryExecutionStatus.SOURCE_ANCHOR_INVALID,
                                        error_class='HierarchySourceMismatch',
                                        error_reason='Recovered hierarchy crossed canonical document/hash identity.',
                                        page_lookups=page_lookups, hierarchy_node_lookups=node_lookups)
                                if not isinstance(metadata.get('page'), int) or not isinstance(metadata.get('source_sha256'), str):
                                    continue
                                rows.append({'doc_id':doc_id,'node_id':node.node_id,'text':node.text,
                                    'page':metadata.get('page'),'metadata':metadata})
                                seen_nodes.add(node.node_id)
                            if rows:
                                recovered.extend(canonical_kohaku_evidence({'evidence':rows}, self.corpus))
                            receipts.append({'channel':'HIERARCHY','seed_node_id':source.packet.chunk_id,
                                'node_ids':[row['node_id'] for row in rows]})
            except SourceAnchorInvalidError as exc:
                return RecoveryBatch(processing_outcome=ProcessingOutcome.SOURCE_ANCHOR_INVALID,
                    execution_status=RecoveryExecutionStatus.SOURCE_ANCHOR_INVALID,
                    error_class=type(exc).__name__, error_reason=str(exc)[:500],
                    page_lookups=page_lookups, hierarchy_node_lookups=node_lookups,
                    receipt={'local_recovery_error': {'class': type(exc).__name__,
                        'reason': str(exc)[:500], 'attempted_pages': [
                            {'doc_id': doc_id, 'page': page} for doc_id, page in sorted(seen_pages)]}})
            except Exception as exc:
                return RecoveryBatch(processing_outcome=ProcessingOutcome.EXTRACTION_FAILED,
                    execution_status=RecoveryExecutionStatus.EVIDENCE_EXTRACTION_FAILED,
                    error_class=type(exc).__name__, error_reason=str(exc)[:500],
                    page_lookups=page_lookups, hierarchy_node_lookups=node_lookups,
                    receipt={'local_recovery_error': {'class': type(exc).__name__,
                        'reason': str(exc)[:500], 'attempted_pages': [
                            {'doc_id': doc_id, 'page': page} for doc_id, page in sorted(seen_pages)]}})
            execution_status = (RecoveryExecutionStatus.EVIDENCE_EXTRACTION_FAILED
                if page_errors and not recovered else RecoveryExecutionStatus.SUCCESS)
            return RecoveryBatch(evidence=tuple(recovered), execution_status=execution_status,
                page_lookups=page_lookups, hierarchy_node_lookups=node_lookups,
                receipt={'local_recovery':receipts, 'page_errors':page_errors,
                    'page_lookup_budget_skipped':skipped_pages,
                    'provider_requests':0,'index_rebuilt':False})

        controller = self.evidence_gap_recovery_controller or EvidenceGapRecoveryController()
        report = await controller.run(question, requirements, evidence,
            retriever=canonical_retrieve, local_recoverer=canonical_local,
            initial_coverage=coverage)
        self.last_evidence_gap_recovery_report = report
        # Keep source-bound packet objects and typed coverage alive until STEP 04
        # validates and consumes the report. Serialize only at answer/logging edges.
        return report

    @staticmethod
    def _accepted_answer(result):
        return (isinstance(result, dict) and result.get('status') == 'answer' and
            result.get('verification') != 'unverified_native_fallback' and
            isinstance(result.get('submission'), dict) and
            result['submission'].get('answer_value') not in {None, '', 'is_blank'})

    @staticmethod
    def _native_first_uses_native(question, native):
        """Validate native result shape and route only explicit blank abstentions to proof."""
        from wattbot.contracts import SubmissionAnswer
        if not isinstance(native, dict) or native.get('status') not in {'answer', 'abstain'}:
            raise ContractError('Malformed native output: invalid status')
        submission = native.get('submission')
        if not isinstance(submission, dict):
            raise ContractError('Malformed native output: submission object is missing')
        try:
            SubmissionAnswer(**submission)
        except (TypeError, ValueError) as exc:
            raise ContractError('Malformed native output: ' + str(exc)) from None
        if submission.get('id') != question.id or submission.get('answer_unit') != question.answer_unit:
            raise ContractError('Malformed native output: question identity or answer unit changed')
        value = submission.get('answer_value')
        if native['status'] == 'answer' and value != 'is_blank':
            return True
        if native['status'] == 'abstain' and value == 'is_blank':
            return False
        raise ContractError('Malformed native status/value combination; proof routing is not a fallback for contract errors')

    def _abstention_from_proof_error(self, question, native, error):
        from wattbot.contracts import SubmissionAnswer
        return {'id': question.id, 'status': 'abstain', 'answer_type': 'scalar',
            'submission': asdict(SubmissionAnswer(question.id, 'is_blank', question.answer_unit,
                'is_blank', 'Generated proof remains unresolved under source verification.')),
            'proof_attempts': list(getattr(error, 'proof_attempts', ())),
            'rejection': str(error), 'failure_stage': getattr(error, 'failure_stage', 'source_bound_proof_unresolved'),
            'evidence': list(getattr(error, 'evidence', ())),
            'native_control': getattr(error, 'native_control', native.get('submission')),
            'verification': 'unresolved_source_bound_proof', 'mock_inference': False}

    @staticmethod
    def _baseline_failure_is_recoverable(native, error=None):
        if getattr(error, 'failure_stage', None) == 'model_reported_insufficient_evidence':
            return True
        # A source-bound proof can fail even when the candidate generated an
        # answer. Treat only the verifier's explicit structured-table gap as
        # recoverable; schema, role, unit, quote, and dimensionality failures
        # remain non-recoverable by default. The normal recovery path still
        # requires authenticated new evidence before it can retry generation.
        if (getattr(error, 'failure_stage', None) == 'source_bound_proof_unresolved' and
                KohakuWattBot._proof_error_has_structured_evidence_gap(error)):
            return True
        if not isinstance(native, dict) or native.get('status') != 'abstain':
            return False
        submission = native.get('submission')
        explanation = submission.get('explanation', '') if isinstance(submission, dict) else ''
        text = explanation.casefold() if isinstance(explanation, str) else ''
        if any(term in text for term in ('contradiction', 'conflicting source', 'incompatible scope',
                'not comparable', 'irreconcilable', 'scope conflict')):
            return False
        return any(term in text for term in ('insufficient evidence', 'missing evidence',
            'not enough evidence', 'could not locate', 'unable to find', 'source evidence'))

    @staticmethod
    def _proof_error_has_structured_evidence_gap(error):
        attempts = getattr(error, 'proof_attempts', ())
        if not isinstance(attempts, (list, tuple)):
            return False
        marker = 'flat row/header unit association requires original structured evidence'
        for attempt in attempts:
            if not isinstance(attempt, dict):
                continue
            issues = attempt.get('issues', ())
            if isinstance(issues, str):
                issues = (issues,)
            if isinstance(issues, (list, tuple)) and any(
                    isinstance(issue, str) and marker in issue.casefold() for issue in issues):
                return True
        return False

    async def _optional_recovery_after_abstention(self, question, native, baseline_result,
                                                   baseline_error=None, baseline_calls=()):
        """Enrich only a failed baseline; accept retry output through the same proof verifier."""
        stage = getattr(baseline_error, 'failure_stage', None)
        recoverable = self._baseline_failure_is_recoverable(native, baseline_error)
        trace = {'architecture': 'baseline_first_optional_recovery_v2',
            'baseline_status': baseline_result.get('status'),
            'baseline_failure_stage': stage,
            'triggered': False, 'retry_status': 'NOT_ATTEMPTED',
            'provider_calls_before_retry': 0, 'new_evidence_ids': [],
            'stop_reason': 'BASELINE_FAILURE_NOT_CLASSIFIED_AS_RECOVERABLE'}
        if not recoverable:
            return baseline_result, trace, list(baseline_calls)

        trace.update(triggered=True, stop_reason='OPTIONAL_ENRICHMENT_PENDING')
        self.last_evidence_gap_recovery_report = None
        self.last_semantic_evidence_coverage = None
        self.last_kohaku_evidence = ()
        requirements = await self.plan_question_requirements(question)
        self.last_question_requirements = requirements
        page_search = None
        try:
            if self.question_page_recovery and self.evidence_gap_recovery_enabled:
                page_search = await self._search_question_pages_before_assessment(question, native)
            coverage = await self.assess_semantic_evidence(question, native, requirements)
            from wattbot.evidence.chains import serialize_coverage_diagnostics
            trace['semantic_coverage'] = serialize_coverage_diagnostics(coverage)
            reasons = ' '.join(row.reason for row in coverage.requirements).casefold()
            contradiction = any(row.assessment.value == 'CONTRADICTED' or row.contradictory_anchors
                for row in coverage.requirements)
            incompatible_scope = any(phrase in reasons for phrase in (
                'incompatible scope', 'not comparable', 'irreconcilable scope'))
            if contradiction or incompatible_scope:
                trace['stop_reason'] = ('AUTHENTICATED_SOURCE_CONTRADICTION' if contradiction
                    else 'AUTHENTICATED_SCOPE_INCOMPATIBILITY')
                return baseline_result, trace, list(baseline_calls)
            report = (await self.recover_evidence_gaps(question, requirements, native, coverage)
                      if requirements is not None else None)
        except Exception as exc:
            trace.update(stop_reason='OPTIONAL_ENRICHMENT_FAILED', error_class=type(exc).__name__,
                         error_reason=str(exc)[:500])
            return baseline_result, trace, list(baseline_calls)

        recovered = tuple(getattr(report, 'recovered_evidence', ())) if report is not None else ()
        try:
            from wattbot.evidence.chains import canonical_kohaku_evidence
            current_ids = {item.packet.id for item in canonical_kohaku_evidence(native, self.corpus)}
        except Exception as exc:
            trace.update(stop_reason='ENHANCED_CONTEXT_SOURCE_VALIDATION_FAILED',
                         error_class=type(exc).__name__)
            return baseline_result, trace, list(baseline_calls)
        new_recovered = tuple(item for item in recovered if item.packet.id not in current_ids)
        page_ids = tuple((page_search or {}).get('selected_ids', ()))
        added_ids = tuple(dict.fromkeys((*page_ids, *(item.packet.id for item in new_recovered))))
        trace['new_evidence_ids'] = list(added_ids)
        trace['recovery_status'] = getattr(getattr(report, 'execution_status', None), 'value', None)
        trace['recovery_stop_reason'] = getattr(report, 'stop_reason', None)
        if not added_ids:
            trace['stop_reason'] = 'NO_MATERIAL_EVIDENCE_IMPROVEMENT'
            return baseline_result, trace, list(baseline_calls)

        trace['stop_reason'] = 'ENHANCED_RETRY_DISPATCHED'
        trace['provider_calls_before_retry'] = sum(len(getattr(getattr(adapter, 'complete', adapter), 'calls', ()))
            for adapter in (self.requirement_planner, self.semantic_relation_assessor))
        call_offset = len(baseline_calls)
        try:
            retry_result, retry_calls = await self.refine_native(question, native,
                max_attempts=1, call_offset=call_offset, extra_evidence=new_recovered)
        except EvidenceError as exc:
            retry_calls = list(getattr(exc, 'completion_calls', ()))
            trace.update(retry_status='REJECTED_BY_AUTHORITATIVE_VALIDATION',
                retry_failure_stage=getattr(exc, 'failure_stage', 'source_bound_proof_unresolved'),
                retry_error=str(exc)[:500])
            return baseline_result, trace, list(baseline_calls) + list(retry_calls)
        except Exception as exc:
            trace.update(retry_status='RETRY_FAILED_CLOSED', error_class=type(exc).__name__,
                         error_reason=str(exc)[:500])
            return baseline_result, trace, list(baseline_calls)

        if self._accepted_answer(retry_result):
            trace['retry_status'] = 'VERIFIED_ANSWER'
            retry_result['optional_semantic_recovery'] = trace
            return retry_result, trace, list(baseline_calls) + list(retry_calls)
        trace['retry_status'] = 'RETRY_NOT_ACCEPTED'
        return baseline_result, trace, list(baseline_calls) + list(retry_calls)

    async def answer(self, question, *, question_metadata=None, question_requirements=None):
        async with self._answer_lock:
            from wattbot.native.kohaku_live import pipeline, answer
            start = time.perf_counter()
            optional_mode = getattr(self, 'optional_semantic_recovery_enabled', False)
            semantic_branch_entered = False
            optional_trace = None
            if getattr(self, 'semantic_proof_integration_enabled', False) or optional_mode:
                self.last_evidence_gap_recovery_report = None
                self.last_semantic_proof_receipt = None
                self.last_question_requirements = None
                self.last_semantic_evidence_coverage = None
                self.last_kohaku_evidence = ()
            self.native_budget.begin(question.id)
            for adapter in (self.requirement_planner, self.semantic_relation_assessor):
                completion = getattr(adapter, 'complete', adapter)
                begin_question = getattr(completion, 'begin_question', None)
                if begin_question is not None:
                    begin_question(question.id)
            if self.diagnostics is not None:
                self.diagnostics.begin(question)
            requirements = question_requirements
            if self.question_requirement_planning and not optional_mode:
                # This runs before KohakuRAG retrieval; all canonical profiles
                # keep it disabled until a budgeted semantic runtime is supplied.
                if requirements is None:
                    requirements = await self.plan_question_requirements(question, metadata=question_metadata)
                self.last_question_requirements = requirements
            if self.pipeline is None:
                self.module, self.pipeline = pipeline(self.root, self.reference, self.index,
                    self.native_budget, replace(self.limits, max_output_tokens=4096), question.id)
            if self.diagnostics is not None:
                self.pipeline = self.diagnostics.attach(self.pipeline)
            expansion_planner = None
            if getattr(self, 'step1_native_query_expansion_enabled', False) and requirements is not None:
                from wattbot.retrieval.query_expansion import RequirementAwareQueryPlanner
                expansion_planner = RequirementAwareQueryPlanner(
                    self.pipeline._planner, question, requirements)
                self.pipeline._planner = expansion_planner
            try:
                from wattbot.native.kohaku_live import NATIVE_QUESTION_ALIGNMENT_CONTRACT
                native_question_prompt_version = getattr(self, 'native_question_prompt_version', 'baseline')
                native_evidence_context_version = getattr(self, 'native_evidence_context_version', 'baseline')
                if native_question_prompt_version == 'answer_slot_alignment_v1':
                    task_contract = NATIVE_QUESTION_ALIGNMENT_CONTRACT
                elif native_question_prompt_version == 'answer_contract_clarity_v1':
                    from wattbot.native.kohaku_live import NATIVE_ANSWER_CONTRACT_CLARITY_V1
                    task_contract = NATIVE_ANSWER_CONTRACT_CLARITY_V1
                else:
                    task_contract = ''
                if native_evidence_context_version != 'baseline':
                    self.pipeline._wattbot_native_context_mode = native_evidence_context_version
                if task_contract:
                    native = await answer(self.module, self.pipeline, question, task_contract=task_contract)
                else:
                    native = await answer(self.module, self.pipeline, question)
            finally:
                if expansion_planner is not None:
                    self.pipeline._planner = expansion_planner.native_planner
            if expansion_planner is not None:
                native['step01_query_expansion'] = expansion_planner.last_trace
            if self.diagnostics is not None:
                self.diagnostics.record('native_selected_context', evidence=native['evidence'])
            step2_diagnostics = None
            step2_coverage = None
            step3_diagnostics = None
            question_page_search = None
            native['mock_inference'] = False
            result = native
            scientific_calls = []
            baseline_native_evidence = list(native.get('evidence', ()))
            baseline_native_submission = native.get('submission')
            proof_on_abstention = getattr(self, 'native_first_proof_on_abstention_enabled', False)
            if proof_on_abstention:
                use_native = self._native_first_uses_native(question, native)
                if use_native:
                    from wattbot.submission.serialization import serialize_explicit_boolean_answer
                    result = serialize_explicit_boolean_answer(question, native)
                else:
                    try:
                        result, scientific_calls = await self.refine_native(question, native)
                    except EvidenceError as exc:
                        if not getattr(exc, 'proof_attempts', None) or not getattr(exc, 'native_control', None):
                            raise
                        scientific_calls = list(getattr(exc, 'completion_calls', ()))
                        result = self._abstention_from_proof_error(question, native, exc)
                result['native_first_proof_on_abstention'] = True
                result['selected_arm'] = 'native' if result is native else 'scientific_proof'
            elif optional_mode:
                # First attempt is the exact candidate baseline. No semantic
                # call, page recovery, or STEP 04 veto may precede it.
                baseline_error = None
                try:
                    if self.head == 'source_bound_scientific':
                        result, scientific_calls = await self.refine_native(question, native)
                except EvidenceError as exc:
                    if not getattr(exc, 'proof_attempts', None) or not getattr(exc, 'native_control', None):
                        raise
                    baseline_error = exc
                    scientific_calls = list(getattr(exc, 'completion_calls', ()))
                    result = self._abstention_from_proof_error(question, native, exc)
                if not self._accepted_answer(result):
                    semantic_branch_entered = True
                    result, optional_trace, scientific_calls = await self._optional_recovery_after_abstention(
                        question, native, result, baseline_error, scientific_calls)
                    question_page_search = native.get('question_page_search')
                    if isinstance(optional_trace.get('semantic_coverage'), dict):
                        step2_diagnostics = optional_trace['semantic_coverage']
                    report = self.last_evidence_gap_recovery_report
                    if report is not None:
                        step3_diagnostics = report.as_dict()
                else:
                    optional_trace = {'architecture': 'baseline_first_optional_recovery_v2',
                        'baseline_status': result.get('status'), 'triggered': False,
                        'retry_status': 'SKIPPED_BASELINE_ACCEPTED', 'provider_calls_before_retry': 0,
                        'new_evidence_ids': [], 'stop_reason': 'BASELINE_ACCEPTED'}
            else:
                question_page_search = None
                if (self.semantic_evidence_chains_enabled and
                        getattr(self, 'evidence_gap_recovery_enabled', False) and
                        getattr(self, 'question_page_recovery', False)):
                    question_page_search = await self._search_question_pages_before_assessment(question, native)
                if self.semantic_evidence_chains_enabled:
                    from wattbot.evidence.chains import serialize_coverage_diagnostics
                    step2_coverage = await self.assess_semantic_evidence(question, native, requirements)
                    step2_diagnostics = serialize_coverage_diagnostics(step2_coverage)
                if getattr(self, 'evidence_gap_recovery_enabled', False):
                    try:
                        self.last_evidence_gap_recovery_report = await self.recover_evidence_gaps(
                            question, requirements, native, step2_coverage)
                        step3_diagnostics = self.last_evidence_gap_recovery_report.as_dict()
                    except Exception as exc:
                        from wattbot.evidence.gap_recovery import RecoveryExecutionStatus
                        step3_diagnostics = {'schema_version': 1,
                            'execution_status': RecoveryExecutionStatus.RETRIEVAL_FAILED.value,
                            'stop_reason': 'TECHNICAL_FAILURE_NO_RECOVERY',
                            'error_class': type(exc).__name__, 'error_reason': str(exc)[:500],
                            'proof_inputs_changed': False}
                        self.last_evidence_gap_recovery_report = None
                if self.head == 'source_bound_scientific':
                    try:
                        result, scientific_calls = await self.refine_native(question, native)
                    except EvidenceError as exc:
                        if not getattr(exc, 'proof_attempts', None) or not getattr(exc, 'native_control', None):
                            raise
                        scientific_calls = list(getattr(exc, 'completion_calls', ()))
                        result = self._abstention_from_proof_error(question, native, exc)
            if not (proof_on_abstention and result is native):
                result = serialize_runtime_answer(question, result,
                    semantic_candidate=getattr(self, 'semantic_candidate_serializer', False),
                    proof_answer_value_preservation=getattr(self, 'answer_serialization_mode',
                        'profile_default') == 'proof_answer_value')
            if getattr(self, 'native_answer_contract_version', 'baseline') == 'clarity_boolean_v1':
                from wattbot.submission.serialization import serialize_explicit_boolean_answer
                result = serialize_explicit_boolean_answer(question, result,
                    allow_embedded_boolean_type=True)
            if self.question_requirement_planning and requirements is not None and (not optional_mode or semantic_branch_entered):
                # Persist a question-only contract for audit. Step 3/4 already
                # consumed the typed value above; it is never source evidence.
                result['question_requirements'] = requirements.as_dict()
            if step2_diagnostics is not None:
                # This serialized receipt is non-authoritative. The typed
                # coverage was consumed by Step 3/4 before this persistence edge.
                result['semantic_evidence_chains'] = step2_diagnostics
            if step3_diagnostics is not None:
                result['evidence_gap_recovery'] = step3_diagnostics
            if question_page_search is not None:
                result['question_page_search_before_assessment'] = question_page_search
            if getattr(self, 'semantic_proof_integration_enabled', False):
                result['semantic_proof_integration'] = self.last_semantic_proof_receipt or {
                    'schema_version': 1, 'non_authoritative': True,
                    'status': 'skipped', 'reason': 'NO_PROOF_VIEW'}
            if self.question_page_recovery:
                result['question_page_recovery'] = True
            if self.scope_operand_selection:
                result['scope_operand_selection'] = True
            if self.operand_query_fallback:
                result['operand_query_fallback'] = True
            if self.source_operand_verification:
                result['source_operand_verification'] = True
            result.update(primary_backbone='kohaku_source_native', answer_head=self.head,
                evidence_complete_selection=self.evidence_selection,
                evidence_ordering=self.evidence_ordering,
                source_span_selection=self.source_span_selection,
                native_calls=self.native_budget.calls, scientific_calls=scientific_calls,
                native_evidence=(baseline_native_evidence if optional_mode else native['evidence']),
                native_submission=baseline_native_submission,
                elapsed_seconds=time.perf_counter() - start,
                actual_dollars=str(sum((Decimal(call['actual_dollars']) for call in
                    self.native_budget.calls + scientific_calls), Decimal(0))))
            if optional_mode and semantic_branch_entered and optional_trace is not None:
                result['optional_semantic_recovery'] = optional_trace
            if (not optional_mode and (self.question_requirement_planning or self.semantic_evidence_chains_enabled)) or semantic_branch_entered:
                def runtime_calls(adapter):
                    completion = getattr(adapter, 'complete', adapter)
                    return list(getattr(completion, 'calls', ()))
                result['semantic_runtime'] = {
                    'planner': {'status': getattr(getattr(self, 'last_question_requirements', None), 'runtime_status', 'inactive'),
                                'calls': runtime_calls(self.requirement_planner)},
                    'assessor': {'status': 'active' if self.semantic_relation_assessor is not None else 'unavailable',
                                 'calls': runtime_calls(self.semantic_relation_assessor)},
                    'coverage': step2_diagnostics,
                    'recovery_status': (getattr(getattr(self, 'last_evidence_gap_recovery_report', None), 'execution_status', None).value
                        if getattr(self, 'last_evidence_gap_recovery_report', None) is not None else
                        step3_diagnostics.get('execution_status') if isinstance(step3_diagnostics, dict) else 'inactive'),
                    'proof_integration': result.get('semantic_proof_integration')}
                semantic_spend = sum((Decimal(call.get('actual_dollars', '0'))
                    for adapter in (self.requirement_planner, self.semantic_relation_assessor)
                    for call in runtime_calls(adapter)), Decimal(0))
                result['actual_dollars'] = str(Decimal(result['actual_dollars']) + semantic_spend)
            return result
