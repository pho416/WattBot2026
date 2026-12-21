"""Opt-in, source-bound Step 1/2/3 navigation for the existing proof head.

Navigation never verifies an answer. The scientific proof evaluator receives the
same packets that the prompt builder displays.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from hashlib import sha256
import json

from wattbot.contracts import ContractError, EvidencePacket
from wattbot.evidence.chains import EvidenceAssessment, EvidenceCoverageDiagnostics, EvidenceChain, RequirementEvidence, KohakuEvidence, ProcessingOutcome, SupportState, SourceAnchor
from wattbot.evidence.question_requirements import QuestionRequirementContract

NAVIGATION_BYTE_LIMIT = 8192
RECOVERED_PACKET_LIMIT = 256
RECOVERED_CHARACTER_LIMIT = 240000


@dataclass(frozen=True)
class ProofNavigationView:
    schema_version: int
    question_sha256: str
    answer_unit: str
    groups: tuple[tuple[str, tuple[str, ...], tuple[tuple[str, str, str], ...], tuple[SourceAnchor, ...]], ...]
    original: tuple[KohakuEvidence, ...]
    recovered: tuple[KohakuEvidence, ...]
    warnings: tuple[str, ...]
    packet_bindings: tuple[tuple[str, str], ...]
    groups_sha256: str


def packet_binding(packet: EvidencePacket) -> str:
    """Snapshot only the bounded proof packet, including nested source metadata."""
    return sha256(json.dumps(asdict(packet), ensure_ascii=False, sort_keys=True).encode()).hexdigest()


def _groups_binding(groups) -> str:
    values = [(identifier, requirements, edges, [asdict(a) for a in anchors])
              for identifier, requirements, edges, anchors in groups]
    return sha256(json.dumps(values, ensure_ascii=False, sort_keys=True).encode()).hexdigest()


def _typed_coverage(coverage) -> bool:
    return (isinstance(coverage, EvidenceCoverageDiagnostics) and
        isinstance(coverage.assessment, EvidenceAssessment) and
        isinstance(coverage.processing_outcome, ProcessingOutcome) and
        isinstance(coverage.requirements, tuple) and isinstance(coverage.chains, tuple) and
        all(isinstance(row, RequirementEvidence) and
            isinstance(row.assessment, EvidenceAssessment) and
            isinstance(row.processing_outcome, ProcessingOutcome) and
            isinstance(row.support_state, SupportState) and
            all(isinstance(anchors, tuple) for anchors in
                (row.support_anchors, row.candidate_anchors, row.contradictory_anchors)) and
            all(isinstance(anchor, SourceAnchor) for anchor in
                row.support_anchors + row.candidate_anchors + row.contradictory_anchors)
            for row in coverage.requirements) and
        all(isinstance(chain, EvidenceChain) and
            isinstance(chain.assessment, EvidenceAssessment) and
            isinstance(chain.processing_outcome, ProcessingOutcome) and
            isinstance(chain.support_state, SupportState) and
            isinstance(chain.anchors, tuple) and
            all(isinstance(anchor, SourceAnchor) for anchor in chain.anchors)
            for chain in coverage.chains))


def _identity(packet: EvidencePacket) -> tuple:
    return (packet.id, packet.doc_id, packet.chunk_id, packet.page,
            packet.source_sha256, packet.source_kind, packet.text)


def _valid_anchor(anchor: SourceAnchor, item: KohakuEvidence) -> bool:
    packet = item.packet
    return (item.source_identity_verified is True and
        anchor.coordinate_space == 'evidence_packet_unicode_codepoint_offsets' and
        (anchor.evidence_id, anchor.doc_id, anchor.node_id, anchor.page,
         anchor.source_sha256, anchor.source_kind) ==
        (packet.id, packet.doc_id, packet.chunk_id, packet.page,
         packet.source_sha256, packet.source_kind) and
        anchor.section_path == tuple(packet.section_path) and
        anchor.bboxes == tuple(packet.bboxes) and anchor.hierarchy == item.hierarchy and
        type(anchor.start) is int and type(anchor.end) is int and
        0 <= anchor.start < anchor.end <= len(packet.text) and
        packet.text[anchor.start:anchor.end] == anchor.quote)


def prepare_view(question, requirements, coverage, original, recovery=None) -> tuple[ProofNavigationView | None, str]:
    """Accept only a typed, bound coverage graph; never parse trusted dict claims."""
    from wattbot.evidence.chains import _build_chains, _table_context, _valid_contract, _validate_evidence
    valid, reason = _valid_contract(question, requirements)
    if not valid:
        return None, 'REQUIREMENTS_UNAVAILABLE: ' + reason
    if (not _typed_coverage(coverage) or coverage.schema_version != 1 or
            coverage.question_sha256 != requirements.question_sha256 or
            coverage.processing_outcome != ProcessingOutcome.SUCCESS or
            coverage.requirements_status != requirements.interpretation_status or
            coverage.requirement_count != len(coverage.requirements)):
        return None, 'INVALID_STEP2_COVERAGE'
    if not isinstance(original, tuple) or any(not isinstance(x, KohakuEvidence) for x in original):
        return None, 'INVALID_ORIGINAL_EVIDENCE'
    recovered = ()
    if recovery is not None:
        from wattbot.evidence.gap_recovery import EvidenceGapRecoveryReport, RecoveryExecutionStatus
        if not isinstance(recovery, EvidenceGapRecoveryReport):
            return None, 'INVALID_TYPED_RECOVERY_BOUNDARY'
        recovery_invalid = []
        if recovery.schema_version != 1 or recovery.question_sha256 != requirements.question_sha256 or recovery.requirements_status != requirements.interpretation_status:
            recovery_invalid.append('IDENTITY_OR_STATUS')
        if not isinstance(recovery.initial_coverage, EvidenceCoverageDiagnostics) or not _typed_coverage(recovery.final_coverage):
            recovery_invalid.append('COVERAGE_TYPE')
        if not isinstance(recovery.recovered_evidence, tuple) or any(not isinstance(x, KohakuEvidence) for x in recovery.recovered_evidence):
            recovery_invalid.append('RECOVERED_PACKET_TYPE')
        if recovery.initial_coverage != coverage:
            recovery_invalid.append('STEP2_COVERAGE_IDENTITY')
        if recovery.execution_status != RecoveryExecutionStatus.SUCCESS:
            recovery_invalid.append('EXECUTION_STATUS')
        if recovery.operation_count_complete is not True or recovery.physical_request_count_complete is not True:
            recovery_invalid.append('ACCOUNTING_COMPLETENESS')
        if tuple(x.packet.id for x in original) != recovery.initial_evidence_ids:
            recovery_invalid.append('INITIAL_EVIDENCE_IDENTITY')
        if tuple(x.packet.id for x in recovery.recovered_evidence) != recovery.recovered_evidence_ids:
            recovery_invalid.append('RECOVERED_EVIDENCE_IDENTITY')
        if len(set(recovery.recovered_evidence_ids)) != len(recovery.recovered_evidence_ids):
            recovery_invalid.append('DUPLICATE_RECOVERED_IDS')
        if set(recovery.recovered_evidence_ids) & set(recovery.initial_evidence_ids):
            recovery_invalid.append('RECOVERED_ID_COLLISION')
        if len(recovery.recovered_evidence) > 24 or recovery.recovered_characters > 48000:
            recovery_invalid.append('RECOVERED_LIMIT')
        if recovery.recovered_characters != sum(len(x.packet.text) for x in recovery.recovered_evidence):
            recovery_invalid.append('RECOVERED_CHARACTER_COUNT')
        if recovery.initial_characters != sum(len(x.packet.text) for x in original):
            recovery_invalid.append('INITIAL_CHARACTER_COUNT')
        if recovery.final_characters != recovery.initial_characters + recovery.recovered_characters:
            recovery_invalid.append('FINAL_CHARACTER_COUNT')
        if len(original) + len(recovery.recovered_evidence) > RECOVERED_PACKET_LIMIT:
            recovery_invalid.append('TOTAL_PACKET_LIMIT')
        if sum(len(x.packet.text) for x in original + recovery.recovered_evidence) > RECOVERED_CHARACTER_LIMIT:
            recovery_invalid.append('TOTAL_CHARACTER_LIMIT')
        if recovery.final_coverage.question_sha256 != requirements.question_sha256:
            recovery_invalid.append('FINAL_COVERAGE_QUESTION_IDENTITY')
        if recovery_invalid:
            return None, 'INVALID_OR_INCOMPLETE_RECOVERY:' + ','.join(recovery_invalid)
        from wattbot.evidence.gap_recovery import RecoveryRoundTrace
        if (not isinstance(recovery.rounds, tuple) or len(recovery.rounds) > 2 or
                any(not isinstance(row, RecoveryRoundTrace) for row in recovery.rounds) or
                not 0 <= recovery.recovery_query_count <= 4 or
                not 0 <= recovery.retrieval_operations <= 4 or
                recovery.physical_requests != 0 or
                not 0 <= recovery.page_lookups <= 2 or
                not 0 <= recovery.hierarchy_node_lookups <= 24 or
                (recovery.stop_reason == 'NO_COVERAGE_PROGRESS' and any(
                    row.progress.source_coverage_count or row.progress.semantic_resolution_count
                    for row in recovery.rounds))):
            return None, 'INVALID_RECOVERY_PROGRESS_OR_BUDGET'
        provenance_ids = {entry.get('evidence_id') for row in recovery.rounds
            for entry in row.node_provenance if isinstance(entry, dict) and
            entry.get('round') == row.round_index and entry.get('channel') in ('local', 'index')}
        if not set(recovery.recovered_evidence_ids) <= provenance_ids:
            return None, 'MISSING_RECOVERY_PROVENANCE'
        recovered = recovery.recovered_evidence
        coverage = recovery.final_coverage
        if coverage.processing_outcome != ProcessingOutcome.SUCCESS:
            return None, 'TECHNICAL_RECOVERY_COVERAGE_FAILURE'
    all_items = original + recovered
    validation, reason = _validate_evidence(all_items)
    if validation != ProcessingOutcome.SUCCESS:
        return None, 'INVALID_SOURCE_EVIDENCE:' + reason
    if (coverage.schema_version != 1 or
            coverage.requirements_status != requirements.interpretation_status or
            coverage.requirement_count != len(coverage.requirements) or
            coverage.evidence_packet_count != len(all_items) or
            coverage.unique_evidence_packet_count != len(all_items) or
            coverage.context_characters != sum(len(x.packet.text) for x in all_items)):
        return None, 'INVALID_COVERAGE_COUNTS'
    by_id = {x.packet.id: x for x in all_items}
    if len(by_id) != len(all_items) or any(not x.source_identity_verified for x in all_items):
        return None, 'DUPLICATE_OR_UNVERIFIED_EVIDENCE'
    rows = {x.requirement_id: x for x in coverage.requirements}
    allowed_ids = {x.id for group in (requirements.facts, requirements.relations,
        requirements.numerical_requirements, requirements.operations, requirements.comparisons,
        requirements.scopes, requirements.table_requirements, requirements.source_roles) for x in group}
    if len(rows) != len(coverage.requirements) or set(rows) != allowed_ids:
        return None, 'INVALID_REQUIREMENT_BINDING'
    warnings = []
    if len({chain.chain_id for chain in coverage.chains}) != len(coverage.chains):
        return None, 'DUPLICATE_CHAIN_ID'
    if any(x.assessment == EvidenceAssessment.CONTRADICTED or x.contradictory_anchors
           for x in rows.values()):
        return None, 'CONTRADICTORY_EVIDENCE_PRESENT'
    groups = []
    expected_chains = {chain.terminal_requirement_id: chain
                       for chain in _build_chains(requirements, rows)}
    entities = {entity.id: entity for entity in requirements.entities}
    for chain in coverage.chains:
        if (chain.assessment != EvidenceAssessment.SUPPORTED or
                chain.processing_outcome != ProcessingOutcome.SUCCESS or
                chain.support_state not in (SupportState.EXPLICIT_TEXTUAL_SUPPORT,
                                            SupportState.VERIFIED_GROUNDED_DERIVATION) or
                not chain.requirement_ids or not set(chain.requirement_ids) <= allowed_ids):
            continue
        expected = expected_chains.get(chain.terminal_requirement_id)
        if (expected is None or chain.requirement_ids != expected.requirement_ids or
                chain.directed_edges != expected.directed_edges or
                chain.bridge_entity_ids != expected.bridge_entity_ids):
            warnings.append('INVALID_CHAIN_DEPENDENCIES_OR_EDGES:' + chain.chain_id)
            continue
        members = [rows.get(identifier) for identifier in chain.requirement_ids]
        if any(x is None or x.assessment != EvidenceAssessment.SUPPORTED or
               x.processing_outcome != ProcessingOutcome.SUCCESS or
               x.support_state not in (SupportState.EXPLICIT_TEXTUAL_SUPPORT,
                                       SupportState.VERIFIED_GROUNDED_DERIVATION) or
               x.missing_links or x.contradictory_anchors or not x.support_anchors for x in members):
            warnings.append('INCOMPLETE_CHAIN:' + chain.chain_id)
            continue
        if any(not _valid_anchor(a, by_id[a.evidence_id]) for a in chain.anchors
               if a.evidence_id in by_id) or any(a.evidence_id not in by_id for a in chain.anchors):
            warnings.append('INVALID_CHAIN_ANCHOR:' + chain.chain_id)
            continue
        member_anchors = {(a.evidence_id, a.start, a.end, a.quote) for row in members for a in row.support_anchors}
        chain_anchor_ids = {(a.evidence_id, a.start, a.end, a.quote) for a in chain.anchors}
        if not chain.anchors or chain_anchor_ids != member_anchors:
            warnings.append('INCOMPLETE_CHAIN_ANCHORS:' + chain.chain_id)
            continue
        required_edges = {(r.subject_entity_id, r.predicate, r.object_entity_id)
            for r in requirements.relations if r.id in chain.requirement_ids}
        if not required_edges <= set(chain.directed_edges):
            warnings.append('MISSING_DIRECTED_EDGE:' + chain.chain_id)
            continue
        if any(a.evidence_id not in by_id or not _valid_anchor(a, by_id[a.evidence_id])
               for row in members for a in row.support_anchors):
            warnings.append('INVALID_REQUIREMENT_ANCHOR:' + chain.chain_id)
            continue
        table_requirements = {item.id: item for item in requirements.table_requirements}
        table_invalid = False
        for row in members:
            for anchor in row.support_anchors:
                if anchor.table_context is None:
                    continue
                candidates = [table_requirements[row.requirement_id]] if row.requirement_id in table_requirements else list(table_requirements.values())
                if not any(_table_context(by_id[anchor.evidence_id].packet, req, entities)[0] ==
                           anchor.table_context for req in candidates):
                    table_invalid = True
        if table_invalid:
            warnings.append('INVALID_TABLE_BINDING:' + chain.chain_id)
            continue
        if any(entity.identity_status != 'exact_mention' for entity in requirements.entities
               if entity.id in chain.bridge_entity_ids):
            warnings.append('AMBIGUOUS_BRIDGE:' + chain.chain_id)
            continue
        linked_roles = [role for role in requirements.source_roles if role.required and
            set(role.requirement_ids) & set(chain.requirement_ids)]
        role_rows = [rows.get(role.id) for role in linked_roles]
        if any(row is None or row.assessment != EvidenceAssessment.SUPPORTED or
               row.support_state not in (SupportState.EXPLICIT_TEXTUAL_SUPPORT,
                                         SupportState.VERIFIED_GROUNDED_DERIVATION) or
               row.processing_outcome != ProcessingOutcome.SUCCESS or not row.support_anchors or
               row.missing_links or row.contradictory_anchors for row in role_rows):
            warnings.append('MISSING_SOURCE_ROLE:' + chain.chain_id)
            continue
        if any(anchor.evidence_id not in by_id or not _valid_anchor(anchor, by_id[anchor.evidence_id])
               for row in role_rows for anchor in row.support_anchors):
            warnings.append('INVALID_SOURCE_ROLE_ANCHOR:' + chain.chain_id)
            continue
        entity_ids = set(chain.bridge_entity_ids)
        entity_ids.update(x.about_entity_id for x in requirements.facts
            if x.id in chain.requirement_ids and x.about_entity_id)
        entity_ids.update(x.about_entity_id for x in requirements.numerical_requirements
            if x.id in chain.requirement_ids and x.about_entity_id)
        entity_ids.update(x.entity_id for x in requirements.scopes
            if x.id in chain.requirement_ids and x.entity_id)
        entity_ids.update(x.entity_id for x in requirements.table_requirements
            if x.id in chain.requirement_ids and x.entity_id)
        if any(entity.identity_status != 'exact_mention' for entity in requirements.entities
               if entity.id in entity_ids):
            warnings.append('AMBIGUOUS_ENTITY:' + chain.chain_id)
            continue
        anchors = tuple({(a.evidence_id, a.start, a.end, a.quote): a
            for a in chain.anchors + tuple(a for row in role_rows for a in row.support_anchors)}.values())
        requirement_ids = chain.requirement_ids + tuple(role.id for role in linked_roles
            if role.id not in chain.requirement_ids)
        groups.append((chain.chain_id, requirement_ids, chain.directed_edges, anchors))
    if not groups:
        return None, 'NO_VERIFIED_CHAIN' + (':' + ','.join(warnings[:4]) if warnings else '')
    return ProofNavigationView(1, requirements.question_sha256, requirements.answer_unit,
        tuple(groups), original, recovered, tuple(warnings),
        tuple((item.packet.id, packet_binding(item.packet)) for item in all_items),
        _groups_binding(groups)), ''


def claim_chain_readiness(requirements: QuestionRequirementContract,
                          view: ProofNavigationView | None) -> tuple[bool, str, str | None]:
    """Require the verified source chain for the typed answer target before proof generation."""
    if not isinstance(requirements, QuestionRequirementContract):
        return False, 'REQUIREMENTS_UNAVAILABLE', None
    if requirements.runtime_status != 'model_response':
        return False, 'REQUIREMENTS_UNAVAILABLE', None
    target = requirements.target
    terminal_id = (target.quantity_id if target.kind == 'quantity' else
                   target.relation_id if target.kind == 'relationship' else None)
    if not terminal_id:
        return False, 'UNSUPPORTED_OR_UNBOUND_ANSWER_TARGET', None
    expected_chain = 'chain:' + terminal_id
    if view is None:
        return False, 'NO_AUTHENTICATED_SUPPORTED_CHAIN', expected_chain
    if not any(group[0] == expected_chain for group in view.groups):
        return False, 'REQUESTED_CLAIM_CHAIN_NOT_SUPPORTED', expected_chain
    return True, 'REQUESTED_CLAIM_CHAIN_SUPPORTED', expected_chain


def validate_proof_target_anchors(proof: dict, requirements: QuestionRequirementContract,
                                  view: ProofNavigationView) -> None:
    """Require every accepted proof fact to cite an anchor in its requested chain.

    Source membership proves that a quote exists. It does not prove that the
    quote supports the question's target. This semantic-layer guard binds the
    already source-verified proof facts to STEP 2's authenticated target chain;
    it does not replace or change the authoritative source verifier.
    """
    ready, reason, chain_id = claim_chain_readiness(requirements, view)
    if not ready or chain_id is None:
        raise ContractError('Proof has no authenticated requested claim chain: ' + reason)
    target_group = next((group for group in view.groups if group[0] == chain_id), None)
    if target_group is None:
        raise ContractError('Proof target chain is absent from semantic navigation.')
    allowed = {(anchor.evidence_id, anchor.doc_id, anchor.source_sha256,
                anchor.start, anchor.end) for anchor in target_group[3]}
    facts = proof.get('facts') if isinstance(proof, dict) else None
    if not isinstance(facts, list) or not facts:
        raise ContractError('Accepted proof has no source-bound facts to bind to its target chain.')
    for fact in facts:
        if not isinstance(fact, dict):
            raise ContractError('Accepted proof fact is not a source-bound record.')
        evidence_id = fact.get('evidence_id')
        doc_id = fact.get('doc_id')
        source_hash = fact.get('source_sha256')
        start, end = fact.get('source_start'), fact.get('source_end')
        if (type(start) is not int or type(end) is not int or start < 0 or end <= start or
                not any(evidence_id == anchor_id and doc_id == anchor_doc and
                        source_hash == anchor_hash and anchor_start <= start and end <= anchor_end
                        for anchor_id, anchor_doc, anchor_hash, anchor_start, anchor_end in allowed)):
            raise ContractError('Proof fact is source-valid but not anchored in the requested claim chain.')


def _reconcile(anchor: SourceAnchor, view: ProofNavigationView, packets: list[EvidencePacket]):
    item = next((x for x in view.original + view.recovered if x.packet.id == anchor.evidence_id), None)
    if (item is None or not _valid_anchor(anchor, item) or
            packet_binding(item.packet) != dict(view.packet_bindings).get(anchor.evidence_id)):
        return None
    matches = [x for x in packets if x.id == anchor.evidence_id]
    packet = matches[0] if len(matches) == 1 else None
    if packet is None or _identity(packet) != _identity(item.packet):
        return None
    if (packet.table != item.packet.table or packet.caption != item.packet.caption or
            packet.spans != item.packet.spans or
            (packet.section_path and tuple(packet.section_path) != anchor.section_path) or
            (packet.bboxes and tuple(packet.bboxes) != anchor.bboxes)):
        return None
    if packet.text[anchor.start:anchor.end] != anchor.quote:
        return None
    from wattbot.grounding.scientific import source_lines
    offset = 0
    line_numbers = []
    for number, line in enumerate(source_lines(packet), 1):
        if offset < anchor.end and offset + len(line) > anchor.start:
            line_numbers.append(number)
        offset += len(line)
    result = {'anchor_id': sha256(f'{anchor.evidence_id}\0{anchor.start}\0{anchor.end}\0{anchor.quote}'.encode()).hexdigest(),
        'source_evidence_id': anchor.evidence_id, 'proof_packet_id': packet.id,
        'doc_id': packet.doc_id, 'page': packet.page, 'source_sha256': packet.source_sha256,
        'source_kind': packet.source_kind, 'start': anchor.start, 'end': anchor.end,
        'lines': [line_numbers[0], line_numbers[-1]],
        'origin': 'recovered' if item in view.recovered else 'original'}
    if anchor.table_context is not None:
        result['table_context'] = dict(anchor.table_context)
    return result


def append_navigation(question, packets, prompt, view: ProofNavigationView, limits, system):
    """Add only complete chain groups that fit both navigation and API body caps."""
    if sha256((question.question + '\0' + question.answer_unit).encode()).hexdigest() != view.question_sha256:
        return prompt
    if _groups_binding(view.groups) != view.groups_sha256 or len({p.id for p in packets}) != len(packets):
        return prompt
    try:
        payload = json.loads(prompt)
    except (TypeError, ValueError):
        return prompt
    base = {'schema_version': 1, 'authority': 'navigation_only_existing_source_bound_verifier_controls',
            'warning': 'These links guide source inspection; cite and verify the original_sources packets, not this section.',
            'source_anchors': [], 'chains': [], 'conflicts': list(view.warnings[:4])}
    def render():
        return json.dumps(payload | {'semantic_evidence_navigation': base}, ensure_ascii=False)
    def fits(candidate):
        if len(json.dumps(base, ensure_ascii=False).encode()) > NAVIGATION_BYTE_LIMIT:
            return False, False
        try:
            limits.request({'model': limits.model, 'messages': [
                {'role': 'system', 'content': system}, {'role': 'user', 'content': candidate}],
                'temperature': 0, 'max_tokens': limits.max_output_tokens,
                'response_format': {'type': 'json_object'},
                'provider': {'max_price': {'request': '0'}}})
        except ContractError:
            return False, True
        return True, False
    for chain_id, requirement_ids, directed_edges, anchors in view.groups:
        mapped = [_reconcile(anchor, view, packets) for anchor in anchors]
        if any(x is None for x in mapped):
            continue
        previous_anchor_count = len(base['source_anchors'])
        seen = {anchor['anchor_id'] for anchor in base['source_anchors']}
        for anchor in mapped:
            if anchor['anchor_id'] not in seen:
                base['source_anchors'].append(anchor)
                seen.add(anchor['anchor_id'])
        group = {'chain_id': chain_id, 'requirement_ids': list(requirement_ids),
                 'directed_edges': [list(x) for x in directed_edges],
                 'anchor_ids': [anchor['anchor_id'] for anchor in mapped]}
        base['chains'].append(group)
        accepted, request_saturated = fits(render())
        if request_saturated:
            return prompt
        if not accepted:
            base['chains'].pop()
            del base['source_anchors'][previous_anchor_count:]
    if not base['chains']:
        return prompt
    return render()
