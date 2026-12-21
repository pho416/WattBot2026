"""Evidence-complete proof selection on native source packets, never gold hints.

Exact source coordinates and explicit scope bindings are checked. Semantic
relevance, requirement decomposition and entailment remain model-assessed.
Candidate numbers are inventories, not automatically accepted operands.
"""
from dataclasses import asdict
from decimal import Decimal
import json
import re

from wattbot.contracts import ContractError, EvidenceError
from wattbot.generation.planning import analyze
from wattbot.grounding.scientific import SYSTEM, evaluate_proof, numbers, proof_prompt, source_lines, span
from wattbot.evidence.upstream_mechanisms import helpers


SELECTION_SYSTEM = SYSTEM + '''
Evidence-complete selection contract:
Before choosing operands, decompose the question into requirements. For status
answer include requirements:[{id,question_quote,role,fact_ids,scope_bindings}].
question_quote is an exact question substring; role is numerator, denominator,
operand, assertion or entity. Each requirement has at least one selected fact ID.
Every expression fact must belong to a requirement. Keep operand order explicit.
scope_bindings is a list of {dimension,question_quote,evidence_id,lines,
source_quote,relation,rationale}. dimension is entity|year|metric|scenario|unit;
relation is exact|supported_alias. Quotes must be verbatim question/source spans.
Bind every critical year/version anchor listed in question_contract. An alias
must be justified by a source span explicitly naming both forms, not a nearby
family measurement. A shared table header is not proof of a model equivalence.
Source-grounded candidate numbers and FinQA rendered rows are navigation aids;
only original packet lines/cells may be cited. Do not cite generated row prose.
For every numeric text fact include number_span:{start,end}, the exact absolute
packet character offsets of its original numeric token from the inventory. A
structured cell fact uses cell instead. Never borrow another operand's unit.
Select all necessary operands, their original units, scales and scopes before
calculating. For divide proofs bind distinct numerator/denominator requirements.
Missing operands, headers, entity identity or scope require status insufficient
with specific missing items and at most two targeted recovery_queries.
Use a concise predicate phrase for a requested action/change, not its already
named object or a modal prefix. Preserve scientifically meaningful negation.
Lists use answer_type list and {op:list,args:[source fact leaves]}, in requested
order; do not silently collapse a list to its first element. Never emit code.
'''


def question_contract(question):
    plan = analyze(question)
    anchors = list(dict.fromkeys(re.findall(r'\b(?:19|20)\d{2}\b', question.question)))
    anchors += [match.group() for match in re.finditer(
        r'\b(?:[A-Z][a-zA-Z]*[- ]?\d+(?:\.\d+)?(?:[A-Za-z]+)?|[A-Z]{2,}-\d+(?:\.\d+)?)\b',
        question.question) if match.group() not in anchors]
    return dict(asdict(plan), critical_anchors=anchors,
                scope_assessment='Question-only suggestions; not verified operand relevance')


def operand_inventory(root, packets):
    group = helpers(root, 'TAT-QA')['get_continuous_tag_slots']
    render = helpers(root, 'FinQA')['table_row_to_text']
    inventory = []
    for packet in packets:
        lines = source_lines(packet)
        tags = [0] + [int(bool(list(numbers(line)))) for line in lines]
        windows = [[start, stop - 1] for start, stop in group(tags)]
        candidates = []
        offset = 0
        total = 0
        for line_index, line in enumerate(lines, 1):
            for match, value in numbers(line):
                total += 1
                if len(candidates) < 64:
                    candidates.append({'lines': [line_index, line_index],
                        'start': offset + match.start(), 'end': offset + match.end(),
                        'original_token': match.group(), 'value': str(value),
                        'adjacent_source_descriptor': line[match.end():match.end() + 80]})
            offset += len(line)
        rows = []
        if packet.table:
            header = packet.table['header']['cells']
            for row_index, row in enumerate(packet.table['rows']):
                if len(row['cells']) != len(header) or any(
                        not isinstance(cell, str) for cell in header + row['cells']):
                    continue
                rows.append({'row': row_index,
                    'navigation_only_finqa_rendering': render(header, row['cells']),
                    'cells': [{'row': row_index, 'column': column,
                               'original_cell': cell, 'original_header': header[column]}
                              for column, cell in enumerate(row['cells'])]})
        inventory.append({'evidence_id': packet.id, 'candidate_numbers': candidates,
            'candidate_count': total, 'inventory_omissions': max(0, total - len(candidates)),
            'tagop_numeric_line_groups': windows, 'table_rows': rows,
            'selection_and_units_verified': False})
    return inventory


def selection_prompt(root, question, packets, issues=()):
    prompt = json.loads(proof_prompt(question, packets, issues))
    prompt['question_contract'] = question_contract(question)
    prompt['source_grounded_candidates'] = operand_inventory(root, packets)
    return json.dumps(prompt, ensure_ascii=False)


def _leaves(expression):
    if not isinstance(expression, dict):
        raise ContractError('Invalid selection expression')
    if 'fact' in expression:
        return {expression['fact']}
    return set().union(*(_leaves(arg) for arg in expression.get('args', [])))


def evaluate_selection(raw, question, packets):
    proof = evaluate_proof(raw, question, packets)
    if proof is None:
        return None
    requirements = raw.get('requirements')
    if not isinstance(requirements, list) or not 1 <= len(requirements) <= 16:
        raise EvidenceError('missing_evidence', 'Explicit operand/evidence requirements are absent')
    facts = {fact['id']: fact for fact in proof['facts']}
    by_packet = {packet.id: packet for packet in packets}
    for original in raw['facts']:
        if original['id'] not in facts or 'value' not in original or 'cell' in original:
            continue
        packet = by_packet[original['evidence_id']]
        coordinates = original.get('number_span')
        if (not isinstance(coordinates, dict) or set(coordinates) != {'start', 'end'} or
                any(type(value) is not int for value in coordinates.values())):
            raise EvidenceError('missing_evidence', 'Numeric operand needs an exact original number_span')
        citation = span(packet, original['lines'])
        selected = [(match, value) for match, value in numbers(citation['quote'])
                    if citation['start'] + match.start() == coordinates['start'] and
                    citation['start'] + match.end() == coordinates['end'] and
                    value == Decimal(original['value'])]
        if len(selected) != 1:
            raise EvidenceError('missing_evidence', 'Numeric operand offsets/value do not identify one original token')
        match, value = selected[0]
        following = citation['quote'][match.end():]
        next_number = next(numbers(following), None)
        if next_number:
            following = following[:next_number[0].start()]
        from wattbot.grounding.scientific import unit_text
        explicit = re.match(r'\s*(thousand|million|billion|trillion)\b', following, re.I)
        if explicit and explicit[1].casefold() not in unit_text(original['unit']).split():
            raise EvidenceError('unsupported_inference', 'Selected operand magnitude is omitted')
        stated = re.match(r'\s*(?:thousand\s+|million\s+|billion\s+|trillion\s+)?'
                          r'(kWh|MWh|GWh|TWh|Wh|kW|MW|GW|W|tCO2e|kg\s+CO2e|liters?|litres?|parameters|percent|%)(?!\w)',
                          following, re.I)
        if stated and not re.search(r'(?<!\w)' + re.escape(unit_text(stated[1])) + r'(?!\w)', unit_text(original['unit'])):
            raise EvidenceError('unsupported_inference', 'Selected operand has a different adjacent source unit')
        facts[original['id']]['number_span'] = coordinates
        facts[original['id']]['original_numeric_token'] = packet.text[coordinates['start']:coordinates['end']]
    assigned, checked, anchors, identifiers = set(), [], set(), set()
    for requirement in requirements:
        identifier = requirement.get('id')
        quote = requirement.get('question_quote')
        selected = requirement.get('fact_ids')
        bindings = requirement.get('scope_bindings')
        if (not isinstance(identifier, str) or not identifier or identifier in identifiers or
                not isinstance(quote, str) or not quote.strip() or quote not in question.question or
                requirement.get('role') not in {'numerator', 'denominator', 'operand', 'assertion', 'entity'} or
                not isinstance(selected, list) or not selected or
                any(not isinstance(fid, str) or fid not in facts for fid in selected) or
                not isinstance(bindings, list)):
            raise ContractError('Invalid question requirement or operand assignment')
        identifiers.add(identifier)
        assigned.update(selected)
        for binding in bindings:
            question_quote, source_quote = binding.get('question_quote'), binding.get('source_quote')
            packet = by_packet.get(binding.get('evidence_id'))
            if (packet is None or not isinstance(question_quote, str) or not question_quote.strip() or
                    question_quote not in question.question or not isinstance(source_quote, str) or
                    not source_quote.strip() or binding.get('dimension') not in
                    {'entity', 'year', 'metric', 'scenario', 'unit'} or not binding.get('rationale') or
                    binding.get('relation') not in {'exact', 'supported_alias'}):
                raise ContractError('Invalid scientific scope binding')
            original = span(packet, binding.get('lines'))
            if source_quote not in original['quote']:
                raise EvidenceError('missing_evidence', 'Scope binding is not in its original source span')
            if packet.doc_id not in {facts[fid]['doc_id'] for fid in selected}:
                raise EvidenceError('missing_evidence', 'Scope belongs to a different operand document')
            for anchor in question_contract(question)['critical_anchors']:
                if re.search(r'(?<!\w)' + re.escape(anchor) + r'(?!\w)', question_quote):
                    if not re.search(r'(?<!\w)' + re.escape(anchor) + r'(?!\w)', source_quote, re.I):
                        raise EvidenceError('missing_evidence', 'Source does not establish the requested year/model version: ' + anchor)
                    anchors.add(anchor)
            checked.append(dict(binding, doc_id=packet.doc_id, page=packet.page,
                                source_sha256=packet.source_sha256, source_start=original['start'],
                                source_end=original['end']))
    missing = set(question_contract(question)['critical_anchors']) - anchors
    if missing or not _leaves(proof['expression']) <= assigned:
        raise EvidenceError('missing_evidence', 'Incomplete operand/scope coverage: ' + ', '.join(sorted(missing)))
    if proof['expression'].get('op') == 'divide':
        left, right = map(_leaves, proof['expression']['args'])
        for role, needed in [('numerator', left), ('denominator', right)]:
            matched = set().union(*(set(item['fact_ids']) for item in requirements if item['role'] == role))
            if not needed <= matched:
                raise EvidenceError('missing_evidence', 'Division operand order is not bound to ' + role)
    refs = json.loads(proof['submission']['ref_id'])
    proof['submission']['ref_id'] = json.dumps(sorted(set(refs) | {binding['doc_id'] for binding in checked}))
    proof['evidence_completeness'] = {'requirements': requirements, 'scope_bindings': checked,
        'all_expression_operands_assigned': True, 'critical_anchors_bound': sorted(anchors),
        'mechanically_checked': True, 'semantic_completeness_is_model_assessed': True}
    return proof
