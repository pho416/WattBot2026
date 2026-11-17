"""One native Kohaku pipeline with an explicitly measured optional answer head."""
from __future__ import annotations

import asyncio
from dataclasses import replace
from decimal import Decimal
from functools import partial
from pathlib import Path
import re
import time

from .common import digest, file_hash
from .answer_serialization import serialize_answer
from .contracts import ContractError
from .corpus import Corpus
from .scientific import refine, native_packets
from .scientific_run import ProofCompletion, read
from .scientific_policy import preserve_categorical_scope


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
            if response.get('usage') != entry['usage'] or not response.get('id'):
                raise ContractError('Native replay response changed')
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
        self.requirement_planner = requirement_planner
        self.last_question_requirements = None
        self.semantic_evidence_chains_enabled = policy.get('semantic_evidence_chains_enabled', False)
        if type(self.semantic_evidence_chains_enabled) is not bool:
            raise ContractError('Semantic evidence chains require an explicit Boolean policy')
        if self.semantic_evidence_chains_enabled and policy.get('controlled_experiment') is not True:
            raise ContractError('Semantic evidence chains require an explicit controlled-experiment profile')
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
            from .evidence_gap_recovery import EvidenceGapRecoveryController
            self.evidence_gap_recovery_controller = (evidence_gap_recovery_controller or
                EvidenceGapRecoveryController())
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

    async def refine_native(self, question, native, *, complete=None):
        if self.diagnostics is not None and self.diagnostics.question_id != question.id:
            self.diagnostics.begin(question)
        if complete is None:
            complete = ProofCompletion(self.budget, self.limits, self.scientific_tag, question.id)
        options = {}
        if self.evidence_selection or self.source_span_selection:
            from .kohaku_recovery import recover_incomplete
            loop = asyncio.get_running_loop()
            def recover(raw, packets, issues):
                if self.pipeline is None:
                    from .kohaku_live import pipeline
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
                    from .kohaku_recovery import recover_geometry_tables, pack_recovery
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
                from .evidence_selection import SELECTION_SYSTEM, evaluate_selection, selection_prompt
                options = {'system': SELECTION_SYSTEM, 'proof_evaluator': evaluate_selection,
                           'prompt_builder': partial(selection_prompt, self.root), 'recover_proof': recover}
            else:
                from .source_selection import SPAN_SYSTEM, evaluate_source_bound, source_prompt
                options = {'system': SPAN_SYSTEM, 'proof_evaluator': partial(evaluate_source_bound, self.root),
                           'prompt_builder': partial(source_prompt, self.root), 'recover_proof': recover}
        if self.evidence_ordering:
            from .evidence_ordering import ordered_prompt
            base_prompt_builder = options.get('prompt_builder')
            if base_prompt_builder is None:
                from .scientific import proof_prompt
                base_prompt_builder = proof_prompt
            def ordered_prompt_builder(question, packets, issues=(), _builder=base_prompt_builder):
                return ordered_prompt(question, packets, _builder,
                    enabled=True, issues=issues, diagnostics=self.diagnostics)
            options['prompt_builder'] = ordered_prompt_builder
        if self.source_operand_verification:
            from .operand_verification import verify_operand_bindings
            evaluator = options['proof_evaluator']
            def verified_proof(raw, question, packets):
                proof = evaluator(raw, question, packets)
                if proof is not None:
                    proof['operand_binding_verification'] = verify_operand_bindings(question, proof, packets)
                return proof
            options['proof_evaluator'] = verified_proof
            options['reject_native_fallback'] = True
        packets = native_packets(native, self.corpus)
        if getattr(self, 'semantic_proof_integration_enabled', False):
            from .semantic_proof_integration import append_navigation, packet_binding, prepare_view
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
                    from .scientific import proof_prompt
                    base_builder = proof_prompt
                from .scientific import SYSTEM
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
                    from .scientific import evaluate_proof
                    semantic_base_evaluator = evaluate_proof
                def semantic_evaluator(raw, q, actual_packets, _evaluator=semantic_base_evaluator):
                    if tuple((packet.id, packet_binding(packet)) for packet in actual_packets) != prompt_bindings:
                        raise ContractError('Proof packets changed after model-visible source construction')
                    return _evaluator(raw, q, actual_packets)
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
            from .scientific import proof_prompt
            prompt_builder_to_trace = options.get('prompt_builder', proof_prompt)
            def traced_prompt(question, packets, issues=(), _builder=prompt_builder_to_trace):
                prompt = _builder(question, packets, issues)
                self.diagnostics.packed_prompt(question, packets, prompt)
                return prompt
            options['prompt_builder'] = traced_prompt
        result = await asyncio.to_thread(refine, question, native,
            packets, complete, max_attempts=2, **options)
        if self.source_span_selection:
            from .source_selection import plain_source_control
            result['raw_response_plain_contract_submission'] = plain_source_control(question, native, result)
        result = preserve_categorical_scope(result, native)
        if self.diagnostics is not None:
            self.diagnostics.record('scientific_result', facts=result.get('facts',[]),
                submission=result['submission'], recovery_trace=result.get('recovery_trace'),
                proof_attempts=result.get('proof_attempts',[]))
            self.diagnostics.commit()
        return result, complete.calls

    async def plan_question_requirements(self, question, *, metadata=None):
        """Run the injected question-only planner before native retrieval.

        The method produces a downstream contract only. It is not passed into
        KohakuRAG retrieval or the current proof prompt (those are later steps).
        """
        if not self.question_requirement_planning:
            return None
        from .question_requirements import unresolved_requirements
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
        from .evidence_chains import (EvidenceChainAssembler, ProcessingOutcome,
            EvidenceExtractionError, SourceAnchorInvalidError,
            canonical_kohaku_evidence, serialize_coverage_diagnostics,
            unassessed_coverage)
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
        from .evidence_chains import serialize_coverage_diagnostics
        return serialize_coverage_diagnostics(
            await self.assess_semantic_evidence(question, native, requirements))

    async def recover_evidence_gaps(self, question, requirements, native, coverage):
        """Run the Step 3 controller without changing proof inputs or answers."""
        from .evidence_gap_recovery import (
            EvidenceGapRecoveryController, RecoveryBatch, RecoveryExecutionStatus,
        )
        from .evidence_chains import ProcessingOutcome, SourceAnchorInvalidError
        from .kohaku_recovery import recover_gap_queries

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
            from .evidence_chains import KohakuEvidence, SourceHierarchy, canonical_kohaku_evidence
            from .evidence_gap_recovery import _contains_exact
            by_packet = {item.packet.id: item for item in current_evidence}
            recovered, page_lookups, node_lookups = [], 0, 0
            receipts = []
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
                        for doc_id, page in page_keys:
                            if (doc_id, page) in seen_pages:
                                continue
                            if page_lookups >= 2:
                                return RecoveryBatch(execution_status=RecoveryExecutionStatus.BUDGET_EXHAUSTED,
                                    error_class='PageLookupLimit', error_reason='Local page/table lookup limit (2) exhausted.',
                                    page_lookups=page_lookups)
                            if doc_id not in self.corpus.documents:
                                return RecoveryBatch(processing_outcome=ProcessingOutcome.SOURCE_ANCHOR_INVALID,
                                    execution_status=RecoveryExecutionStatus.SOURCE_DOCUMENT_UNAVAILABLE,
                                    error_class='UnknownDocument', error_reason=f'No canonical document manifest for {doc_id}.',
                                    page_lookups=page_lookups)
                            seen_pages.add((doc_id, page)); page_lookups += 1
                            packets = await asyncio.to_thread(self.corpus.recover_tables, doc_id, page,
                                                              geometry_adapter=True)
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
                    page_lookups=page_lookups, hierarchy_node_lookups=node_lookups)
            except Exception as exc:
                return RecoveryBatch(processing_outcome=ProcessingOutcome.EXTRACTION_FAILED,
                    execution_status=RecoveryExecutionStatus.EVIDENCE_EXTRACTION_FAILED,
                    error_class=type(exc).__name__, error_reason=str(exc)[:500],
                    page_lookups=page_lookups, hierarchy_node_lookups=node_lookups)
            return RecoveryBatch(evidence=tuple(recovered), page_lookups=page_lookups,
                hierarchy_node_lookups=node_lookups, receipt={'local_recovery':receipts,
                    'provider_requests':0,'index_rebuilt':False})

        controller = self.evidence_gap_recovery_controller or EvidenceGapRecoveryController()
        report = await controller.run(question, requirements, evidence,
            retriever=canonical_retrieve, local_recoverer=canonical_local,
            initial_coverage=coverage)
        self.last_evidence_gap_recovery_report = report
        return report.as_dict()

    async def answer(self, question, *, question_metadata=None, question_requirements=None):
        async with self._answer_lock:
            from .kohaku_live import pipeline, answer
            start = time.perf_counter()
            if getattr(self, 'semantic_proof_integration_enabled', False):
                self.last_evidence_gap_recovery_report = None
                self.last_semantic_proof_receipt = None
                self.last_question_requirements = None
                self.last_semantic_evidence_coverage = None
                self.last_kohaku_evidence = ()
            self.native_budget.begin(question.id)
            if self.diagnostics is not None:
                self.diagnostics.begin(question)
            requirements = question_requirements
            if self.question_requirement_planning:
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
            native = await answer(self.module, self.pipeline, question)
            if self.diagnostics is not None:
                self.diagnostics.record('native_selected_context', evidence=native['evidence'])
            step2_diagnostics = None
            step2_coverage = None
            if self.semantic_evidence_chains_enabled:
                from .evidence_chains import serialize_coverage_diagnostics
                step2_coverage = await self.assess_semantic_evidence(question, native, requirements)
                step2_diagnostics = serialize_coverage_diagnostics(step2_coverage)
            step3_diagnostics = None
            if getattr(self, 'evidence_gap_recovery_enabled', False):
                try:
                    step3_diagnostics = await self.recover_evidence_gaps(
                        question, requirements, native, step2_coverage)
                except Exception as exc:
                    # Recovery remains non-authoritative and never alters the
                    # existing answer/proof inputs when diagnostics fail.
                    from .evidence_gap_recovery import RecoveryExecutionStatus
                    step3_diagnostics = {'schema_version': 1,
                        'execution_status': RecoveryExecutionStatus.RETRIEVAL_FAILED.value,
                        'stop_reason': 'TECHNICAL_FAILURE_NO_RECOVERY',
                        'error_class': type(exc).__name__, 'error_reason': str(exc)[:500],
                        'proof_inputs_changed': False}
            native['mock_inference'] = False
            result = native
            scientific_calls = []
            if self.head == 'source_bound_scientific':
                result, scientific_calls = await self.refine_native(question, native)
            result = serialize_answer(question, result)
            if self.question_requirement_planning and requirements is not None:
                # A question-only contract receipt is exposed for the next
                # evidence stage; it is not injected into current proof prompts.
                result['question_requirements'] = requirements.as_dict()
            if step2_diagnostics is not None:
                # Diagnostic-only. It neither edits model requests nor changes
                # source-bound proof, answer, citation, or abstention decisions.
                result['semantic_evidence_chains'] = step2_diagnostics
            if step3_diagnostics is not None:
                result['evidence_gap_recovery'] = step3_diagnostics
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
                native_evidence=native['evidence'], native_submission=native['submission'],
                elapsed_seconds=time.perf_counter() - start,
                actual_dollars=str(sum((Decimal(call['actual_dollars']) for call in
                    self.native_budget.calls + scientific_calls), Decimal(0))))
            return result
