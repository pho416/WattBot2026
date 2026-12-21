"""Experimental source-local identifier/metric/scope checks, not semantic entailment."""
from decimal import Decimal
import re

from wattbot.contracts import EvidenceError
from wattbot.retrieval.scope_selection import METRICS, SCENARIOS, aliases_for, requirements
from wattbot.grounding.scientific import PLAIN, numbers, unit_text


def identifier_text(text):
    return re.sub(r'([A-Za-z])\s+(?=\d)', r'\1', text.casefold())


def identifier_present(entity, text):
    return bool(re.search(r'(?<!\w)' + re.escape(identifier_text(entity)) + r'(?!\w)', identifier_text(text)))


def explicitly_negated(phrase, text):
    return bool(re.search(r'\b(?:not|no|without|excluding|excludes?)\s+(?:the\s+)?' +
                          re.escape(identifier_text(phrase)) + r'(?!\w)', identifier_text(text)))


def source_aliases(entity, text):
    if entity is None:
        return []
    definitions = list(re.finditer(r'([A-Za-z][A-Za-z0-9 .-]{2,70})\s*\(([A-Z][A-Z0-9-]{1,12})\)', text))
    aliases = aliases_for(entity, text) + [match[2] for match in definitions if identifier_present(entity, match[1])]
    return list(dict.fromkeys(alias for alias in aliases if alias == entity or
        all(identifier_present(entity, match[1]) for match in definitions if match[2].casefold() == alias.casefold())))


def table_caption(packet, source_start):
    prefix = packet.text[:source_start]
    captions = list(re.finditer(r'(?mi)^\s*Table\s+\d+[.:]\s*[^\n]*(?:\n[^\n]*)?', prefix))
    if captions:
        return captions[-1].group()
    if packet.caption and packet.caption in packet.text:
        return packet.caption
    return ''


def linked_footnotes(packet, token_text):
    markers = list(dict.fromkeys(re.findall(PLAIN + r'\s*(?:\[([a-z])\]|\s+([a-z])\s*$)', token_text)))
    notes = []
    for bracketed, separated in markers:
        marker = bracketed or separated
        matched = list(re.finditer(r'(?m)^\s*' + re.escape(marker) + r'(?:[.):]\s*|(?=[A-Z]))[^\n]+', packet.text))
        if len(matched) != 1:
            raise EvidenceError('insufficient_source_fidelity', 'Unresolved selected-cell footnote: original definition absent or ambiguous')
        note = matched[0]
        notes.append({'marker': marker, 'start': note.start(), 'end': note.end(), 'original_quote': note.group()})
    return notes


def source_descriptor(fact, packet):
    quote = packet.text[fact['source_start']:fact['source_end']]
    if quote != fact['original_quote'] or fact['source_sha256'] != packet.source_sha256 or fact['page'] != packet.page or fact['doc_id'] != packet.doc_id:
        raise EvidenceError('insufficient_source_fidelity', 'Operand provenance differs from the original packet')
    cell = fact.get('cell_binding')
    caption = table_caption(packet, fact['source_start'])
    fidelity_issues = []
    if cell:
        geometry = packet.source_kind == 'original_pdf_geometry_table'
        if geometry:
            from wattbot.corpus.table_geometry import numeric_cell_binding, validate_geometry_packet
            validate_geometry_packet(packet)
            row = packet.table['rows'][cell['row']]
            identity = ' '.join(row['cells'][c] for c in packet.table['identity_columns'])
            annotation = numeric_cell_binding(packet, cell['row'], cell['column'])
            # Reconstruct these fields from the validated packet, not fact assertions.
            if (cell['original_cell_quote'] != row['cells'][cell['column']] or
                    cell['original_column_header'] != packet.table['header']['cells'][cell['column']]):
                raise EvidenceError('insufficient_source_fidelity', 'Geometry operand cell/header differs from source')
            caption = packet.caption
        else:
            identity = cell['original_row_label']
        descriptor = quote + ' ' + identity + ' ' + cell['original_column_header'] + ' ' + caption
        metric_descriptor = cell['original_column_header'] + ' ' + fact['unit']
        numeric_span = cell.get('cell_span')
        notes = annotation['linked_footnotes'] if geometry and annotation else ([] if geometry else linked_footnotes(packet, cell['original_cell_quote']))
        if geometry and annotation:
            numeric_span = annotation['numeric_span']
    else:
        matches = [(match, value) for match, value in numbers(quote) if value == Decimal(fact['value'])]
        if len(matches) != 1:
            raise EvidenceError('missing_evidence', 'Unresolved operand: value does not identify one bound original token')
        match = matches[0][0]
        numeric_span = {'start': fact['source_start'] + match.start(), 'end': fact['source_start'] + match.end()}
        following = quote[match.end():]
        next_number = next(numbers(following), None)
        following = following[:next_number[0].start()] if next_number else following
        inline_unit = unit_text(fact['unit']) in unit_text(following)
        if inline_unit and re.search(r'[.!?]\s+', quote):
            caption = ''
        if caption:
            start = packet.text.rfind('\n', 0, numeric_span['start']) + 1
            end = packet.text.find('\n', numeric_span['end'])
            identity = packet.text[start:end if end >= 0 else len(packet.text)]
            descriptor = identity + ' ' + caption
            if not inline_unit:
                fidelity_issues.append('Unresolved table column: flat row/header unit association requires original structured evidence')
        else:
            boundaries = list(re.finditer(r'(?<=[.!?])\s+', quote))
            start = max([boundary.end() for boundary in boundaries if boundary.end() <= match.start()] or [0])
            end = min([boundary.start() for boundary in boundaries if boundary.start() >= match.end()] or [len(quote)])
            identity = quote[start:end]
            descriptor = identity
            if not inline_unit and unit_text(fact['unit']) not in {'1', 'is_blank', 'multiplier'}:
                fidelity_issues.append('Unresolved original value-to-unit association: non-cell operand lacks adjacent source unit')
        metric_descriptor = fact['unit'] + ' ' + fact['original_unit_anchor']
        notes = linked_footnotes(packet, quote[match.start():match.end() + 8])
    descriptor += ' ' + ' '.join(note['original_quote'] for note in notes)
    return {'identity_source': identity, 'scope_source': descriptor,
            'metric_source': metric_descriptor, 'numeric_span': numeric_span,
            'table_caption_quote': caption, 'column_binding': cell,
            'fidelity_issues': fidelity_issues,
            'linked_footnotes': notes, 'footnote_linkage_checked': bool(notes),
            'footnote_semantic_entailment_verified': False}


def _direct_efficiency_question(question, roles):
    """Limit the new role to explicit, unqualified reported-level questions."""
    if len(roles) != 1 or not roles[0]['entity']:
        return False
    entity = re.escape(identifier_text(roles[0]['entity'])) + r"(?:['’]s)?"
    metric = r'(?:(?:training|inference|operational|embodied)\s+)?efficiency'
    text = identifier_text(question.question).strip(' ?.').strip()
    return bool(re.fullmatch(r'(?:what\s+(?:is|was)\s+(?:the\s+)?)?' + entity + r'\s+' + metric,
        text, re.I) or re.fullmatch(r'what\s+(?:is|was)\s+(?:the\s+)?' + metric + r'\s+of\s+' + entity,
        text, re.I))


def _reported_efficiency_level(fact, descriptor, aliases):
    """Review a direct level, never infer efficiency from an arbitrary percent.

    Identity, source span and token transcription have already been checked.
    Keep the subject adjacent to the metric/predicate and the percent or explicit
    dimensionless-fraction label adjacent to the selected token. Changes,
    conditional claims and denominator-bearing rates are not this frame.
    """
    source_unit = unit_text(fact['unit'])
    if source_unit not in {'percent', '1'} or not aliases:
        return False
    if descriptor['column_binding']:
        return source_unit == 'percent' and bool(re.fullmatch(r'efficiency\s*\(\s*(?:%|percent)\s*\)',
            descriptor['column_binding']['original_column_header'].strip(), re.I))
    quote = fact['original_quote']
    start = descriptor['numeric_span']['start'] - fact['source_start']
    end = descriptor['numeric_span']['end'] - fact['source_start']
    prefix = identifier_text(quote[:start]).strip()
    suffix = quote[end:].strip()
    unit_frame = r'(?:%|percent)\s*\.?' if source_unit == 'percent' else r'as a dimensionless fraction\s*\.?'
    if not re.fullmatch(unit_frame, suffix, re.I):
        return False
    return any(re.fullmatch(r'(?:the\s+)?' + re.escape(identifier_text(alias)) +
        r"(?:['’]s)?\s+(?:(?:training|inference|operational|embodied)\s+)?"
        r'efficiency\s+(?:is|was)\s*', prefix, re.I) for alias in aliases)


def verify_operand_bindings(question, proof, packets):
    numeric = [fact for fact in proof['facts'] if 'value' in fact and 'unit' in fact]
    if not numeric:
        return {'status': 'not_applicable_categorical', 'semantic_entailment_verified': False, 'bindings': []}
    parsed_roles = requirements(question)
    direct_efficiency = bool(re.search(r'\befficiency\b', question.question, re.I)
        and unit_text(question.answer_unit) == 'percent')
    if direct_efficiency:
        if (len(numeric) != 1 or proof['expression'] != {'fact': numeric[0]['id']} or
                not _direct_efficiency_question(question, parsed_roles) or
                re.search(r'\b(?:change|difference|relative|increase|decrease|improvement|reduction|points?|ratio|divided|versus|compare)\b',
                          question.question, re.I)):
            raise EvidenceError('missing_evidence', 'Efficiency change or ratio requires explicit operand roles; a reported level is not a substitute')
        # Local to the optional verifier: no new retrieval aliases or OFF-mode
        # question planning behavior is introduced by this reviewed metric.
        parsed_roles = [dict(role, metrics=['efficiency'], numeric=True) for role in parsed_roles]
    roles = [role for role in parsed_roles if role['numeric']]
    if not roles:
        raise EvidenceError('missing_evidence', 'Unresolved numeric operand: requested roles are not parsed')
    scenarios = {role['scenario'] for role in roles if role['scenario']}
    by_packet = {packet.id: packet for packet in packets}
    bindings, errors, assigned = [], [], set()
    for fact in numeric:
        packet = by_packet[fact['evidence_id']]
        try:
            descriptor = source_descriptor(fact, packet)
        except EvidenceError as exc:
            errors.append(str(exc))
            continue
        errors.extend(descriptor['fidelity_issues'])
        compatible, reasons = [], []
        for index, role in enumerate(roles):
            entity = role['entity']
            aliases = source_aliases(entity, packet.text)
            if entity and not any(identifier_present(alias, descriptor['identity_source']) and
                                  not explicitly_negated(alias, descriptor['identity_source']) for alias in aliases):
                reasons.append('entity/model identity mismatch for ' + entity)
                continue
            if direct_efficiency and not _reported_efficiency_level(fact, descriptor, aliases):
                reasons.append('reported efficiency percentage is not bound to the requested subject and metric')
                continue
            if not direct_efficiency and not any(any(re.search(r'(?<!\w)' + re.escape(alias) + r'(?!\w)', descriptor['metric_source'], re.I)
                           for alias in METRICS[metric]) for metric in role['metrics']):
                reasons.append('metric/header mismatch')
                continue
            if any(explicitly_negated(alias, note['original_quote'])
                   for note in descriptor['linked_footnotes']
                   for metric in role['metrics'] for alias in (('efficiency',) if metric == 'efficiency' else METRICS[metric])):
                reasons.append('Table-local note excludes the requested metric')
                continue
            source_years = set(re.findall(r'\b(?:19|20)\d{2}\b', descriptor['scope_source']))
            if role['years'] and not set(role['years']) <= source_years:
                reasons.append('unresolved or conflicting source year')
                continue
            scenario = role['scenario'] or (next(iter(scenarios)) if len(scenarios) == 1 else None)
            if scenario:
                matched = {name for name, aliases in SCENARIOS.items() if any(
                    re.search(r'(?<!\w)' + re.escape(alias) + r'(?!\w)', descriptor['scope_source'], re.I) and
                    not explicitly_negated(alias, descriptor['scope_source']) for alias in aliases)}
                families = [set(['training', 'inference']), set(['operational', 'embodied']),
                            set(['site water', 'source water']), set(['measured', 'projected'])]
                if scenario not in matched or any(scenario in family and len(matched & family) > 1 for family in families):
                    reasons.append('unresolved or conflicting scenario/boundary')
                    continue
                if (descriptor['linked_footnotes'] and scenario == 'training' and
                        re.search(r'\b(?:only|solely|exclusively|pure)\b', question.question, re.I) and
                        matched & {'operational', 'embodied'}):
                    reasons.append('Table-local note broadens an explicitly exclusive training scope')
                    continue
            compatible.append(index)
        if len(compatible) != 1:
            errors.append(f"Unresolved operand {fact['id']}: " + '; '.join(reasons or ['ambiguous required roles']))
            continue
        role_index = compatible[0]
        assigned.add(role_index)
        bindings.append({'fact_id': fact['id'], 'role_index': role_index, 'role': roles[role_index],
                         'doc_id': fact['doc_id'], 'page': fact['page'], 'source_sha256': fact['source_sha256'],
                         'value': fact['value'], 'unit': fact['unit'], **descriptor,
                         'explicit_source_aliases': source_aliases(roles[role_index]['entity'], packet.text),
                         'semantic_entailment_verified': False})
    if set(range(len(roles))) != assigned:
        errors.append('Unresolved required operand roles: ' + str(sorted(set(range(len(roles))) - assigned)))
    expression = proof['expression']
    if expression.get('op') in {'divide', 'subtract', 'pair'} and len(roles) == 2:
        def leaves(node):
            if 'fact' in node:
                return {node['fact']}
            return set().union(*(leaves(arg) for arg in node.get('args', [])))
        for position, argument in enumerate(expression.get('args', [])):
            if position >= 2 or not leaves(argument) <= {item['fact_id'] for item in bindings if item['role_index'] == position}:
                errors.append('Unresolved noncommutative computation role/order')
    result = {'status': 'unresolved' if errors else 'source_constraints_checked', 'bindings': bindings,
              'required_roles': roles, 'issues': errors, 'semantic_entailment_verified': False}
    if errors:
        error = EvidenceError('missing_evidence', 'Source-bound operand verification: ' + ' | '.join(errors))
        error.operand_binding_assessment = result
        raise error
    return result
