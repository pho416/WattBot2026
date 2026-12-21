"""Source-native span selection without a duplicate learned-model schema.

TAGOP's original grouping receives source-coordinate tags, not learned logits.
FinQA's original table rendering remains navigation-only. Relevance and semantic
scope remain assessed by the existing scientific proof, not fabricated labels.
"""
from copy import deepcopy
import json
import re
from decimal import Decimal

from wattbot.contracts import ContractError, EvidenceError
from wattbot.corpus.store import clean
from wattbot.generation.planning import analyze
from wattbot.grounding.scientific import SYSTEM, evaluate_proof, proof_prompt, span
from wattbot.evidence.upstream_mechanisms import helpers

RATE_RANGE = re.compile(r'(?<![\w.])(\d+(?:\.\d+)?)\s*[-–−]\s*(\d+(?:\.\d+)?)\s*'
                        r'(?:per\s+second|req(?:uest)?s?\s*/\s*s(?:ec(?:ond)?s?)?|rps)(?!\w)', re.I)


SPAN_SYSTEM = SYSTEM + '''
Select source evidence by coordinates before reasoning. For a Boolean assertion
you may supply quote_lines:true instead of facts.text: Python copies the exact
complete original bound lines, never a generated paraphrase. Keep an explicit
statement verdict/rationale. For categorical answers use an exact minimal term.
Question requirements are navigation suggestions, not gold labels. Complete all
required operands/scopes/units before calculation; request targeted source search
if incomplete. Table row navigation is generated text, never a source quotation.
For a requested list use answer_type:list and {op:list,args:[source fact leaves]}
in requested order; preserve all values, including zero. For action questions,
select the concise source predicate, not its already question-named object.
If the question specifies a numeric request-rate range, bind that exact range in
the original entity/assertion quote or a support_fact. Other low-rate scenarios
are not interchangeable. If absent, request the exact rate/condition passage.
'''


def rate_requirements(question):
    return [dict(original_question_quote=match.group(), lower=match[1], upper=match[2],
                 unit='requests per second') for match in RATE_RANGE.finditer(question.question)]


def rate_recovery_queries(question):
    match = RATE_RANGE.search(question.question)
    if not match:
        return []
    suffix = re.split(r'\.\s+(?:Which|What|Who)\b', question.question[match.start():], maxsplit=1, flags=re.I)[0]
    return list(dict.fromkeys([suffix[:500], question.question[:500]]))


def require_rate_evidence(question, proof):
    requirements = rate_requirements(question)
    if not requirements:
        return
    bound = []
    for fact in proof['facts']:
        for match in RATE_RANGE.finditer(clean(fact['original_quote'])):
            bound.append((Decimal(match[1]), Decimal(match[2])))
    missing = [item for item in requirements if (Decimal(item['lower']), Decimal(item['upper'])) not in bound]
    if missing:
        raise EvidenceError('missing_evidence', 'Requested request-rate range is not in selected entity/assertion evidence: ' +
                            '; '.join(item['original_question_quote'] for item in missing))
    proof['source_bound_rate_requirements'] = requirements


def plain_source_control(question, native, result):
    from wattbot.grounding.scientific_policy import preserve_categorical_scope
    from wattbot.submission.serialization import serialize_answer
    packets = {packet['id']: packet for packet in result['evidence']}
    from wattbot.contracts import EvidencePacket, SourceSpan
    from dataclasses import fields
    names = {field.name for field in fields(EvidencePacket)}
    for attempt in result['proof_attempts']:
        if any(identifier not in packets for identifier in attempt['evidence_ids']):
            # An earlier attempt can contain a recovered packet excluded after
            # source revalidation. Its source snapshot is unavailable here.
            continue
        selected = []
        for identifier in attempt['evidence_ids']:
            packet = {key: value for key, value in packets[identifier].items() if key in names}
            packet['spans'] = [SourceSpan(**item) for item in packet['spans']]
            selected.append(EvidencePacket(**packet))
        try:
            proof = evaluate_proof(attempt['raw_proof'], question, selected)
        except (ContractError, EvidenceError, KeyError, ValueError, TypeError):
            proof = None
        if proof is not None:
            return serialize_answer(question, preserve_categorical_scope(proof, native))['submission']
    return serialize_answer(question, native)['submission']


def source_prompt(root, question, packets, issues=()):
    prompt = json.loads(proof_prompt(question, packets, issues))
    prompt['question_evidence_requirements'] = analyze(question).__dict__ | {
        'slots': [slot.__dict__ for slot in analyze(question).slots],
        'semantic_completeness_is_model_assessed': True}
    if rate_requirements(question):
        prompt['question_evidence_requirements']['request_rate_ranges'] = rate_requirements(question)
    renderer = helpers(root, 'FinQA')['table_row_to_text']
    navigation = []
    for packet in packets:
        if packet.table:
            header = packet.table['header']['cells']
            rows = []
            for index, row in enumerate(packet.table['rows']):
                if len(row['cells']) == len(header) and all(isinstance(cell, str) for cell in header + row['cells']):
                    rows.append({'row': index, 'navigation_only': renderer(header, row['cells'])})
            navigation.append({'evidence_id': packet.id, 'rows': rows})
    if navigation:
        prompt['finqa_source_row_navigation'] = navigation
    return json.dumps(prompt, ensure_ascii=False)


def source_coordinates(root, packet, quote):
    if not isinstance(quote, str) or not quote.strip():
        raise ContractError('A nonempty original source quote is required')
    pattern = r'\s+'.join(re.escape(piece) for piece in quote.split())
    matches = list(re.finditer(pattern, packet.text))
    if len(matches) != 1:
        raise EvidenceError('missing_evidence', 'Source quote absent or ambiguous; no inferred coordinates')
    match = matches[0]
    tags = [0] + [int(match.start() <= index < match.end()) for index in range(len(packet.text))]
    intervals = helpers(root, 'TAT-QA')['get_continuous_tag_slots'](tags)
    if len(intervals) != 1:
        raise ContractError('Unexpected native source span grouping')
    start, end = intervals[0][0] - 1, intervals[0][1] - 1
    if clean(packet.text[start:end]) != clean(quote):
        raise EvidenceError('missing_evidence', 'Grouped source span changed the quote')
    lines = [packet.text[:start].count('\n') + 1,
             packet.text[:end - 1].count('\n') + 1]
    return {'lines': lines, 'start': start, 'end': end, 'original_quote': packet.text[start:end]}


def evaluate_source_bound(root, raw, question, packets):
    adapted = deepcopy(raw)
    if adapted.get('status') != 'answer':
        return evaluate_proof(adapted, question, packets)
    by_id = {packet.id: packet for packet in packets}
    normalizations = []
    for fact in adapted.get('facts', []):
        packet = by_id.get(fact.get('evidence_id'))
        if packet is None:
            raise ContractError('Unknown original source ID')
        if fact.get('quote_lines') is True:
            if adapted.get('answer_type') != 'boolean' or 'text' in fact or 'value' in fact:
                raise ContractError('Copied source lines are only a Boolean assertion contract')
            fact['text'] = span(packet, fact['lines'])['quote']
            normalizations.append({'fact': fact['id'], 'reason': 'Copy original Boolean assertion lines, not generated prose'})
        elif 'text' in fact and 'value' not in fact and 'cell' not in fact:
            declared = span(packet, fact['lines'])
            if clean(fact['text']) not in clean(declared['quote']):
                located = source_coordinates(root, packet, fact['text'])
                normalizations.append({'fact': fact['id'], 'original_lines': fact['lines'],
                    'selected_source_span': located,
                    'reason': 'Unique exact whitespace-only original quote locates source-native span; no paraphrase or punctuation repair'})
                fact['lines'] = located['lines']
    proof = evaluate_proof(adapted, question, packets)
    if proof is not None:
        require_rate_evidence(question, proof)
        proof['source_coordinate_selection'] = normalizations
        proof['evidence_requirement_assessment'] = {
            'mechanism': 'Existing question-specific fact scope rationales, expression leaves, source/cell units and Decimal checks',
            'semantic_completeness_is_model_assessed': True,
            'duplicate_explicit_requirement_schema': False}
    return proof
