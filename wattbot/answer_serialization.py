"""Lossless task serialization without inferring new scientific facts."""
import re
from .corpus import clean


def predicate_phrase(question, value, facts):
    if not re.search(r'\bwhat\b.*\b(?:happened|doing|done|action|change)\b', question, re.I):
        return value
    if not any(clean(value) in clean(fact.get('original_quote', '')) for fact in facts):
        return value
    revised = value
    if re.search(r'\bconsidering\b.*\bdoing\b', question, re.I):
        revised = re.sub(r'^considering\s+', '', revised, flags=re.I)
    for suffix in re.finditer(r'\s+(?:of\s+)?(?:its|their|the)\s+', revised):
        predicate, named_object = revised[:suffix.start()], revised[suffix.end():]
        if (len(re.findall(r'\w+', named_object)) >= 2 and
                named_object.casefold() in question.casefold() and
                not re.search(r'\b(?:not|never|no|without)\b', named_object, re.I)):
            revised = predicate
            break
    return revised if revised and revised in value else value


def serialize_answer(question, result):
    submission = result['submission']
    value = submission['answer_value'].strip()
    changes = []
    if result.get('answer_type') == 'categorical':
        entity_question = re.search(r'\bwhich\b.*\b(?:accelerator|gpu|device|model)\b', question.question, re.I)
        identifiers = list(dict.fromkeys(re.findall(r'\b[A-Z][A-Za-z-]*\d+(?:\.\d+)?[A-Za-z0-9-]*(?![\w.])', value)))
        supported = any(clean(value) in clean(fact.get('original_quote', '')) for fact in result.get('facts', []))
        if entity_question and len(identifiers) == 1 and supported and value != identifiers[0]:
            changes.append({'reason': 'Select the sole original identifier in the source-supported entity assertion; retain rate/scope reasoning in facts, not in the final entity answer',
                            'before': value, 'after': identifiers[0]})
            value = identifiers[0]
        predicate = predicate_phrase(question.question, value, result.get('facts', []))
        if predicate != value:
            changes.append({'reason': 'Source-supported action predicate; omit only the object already named verbatim in the question and its explicitly requested considering prefix',
                            'before': value, 'after': predicate})
            value = predicate
    boolean = re.match(r'^\s*true\s+or\s+false\b', question.question, re.IGNORECASE)
    if boolean and value.casefold() in {'true', 'false'}:
        revised = '1' if value.casefold() == 'true' else '0'
        changes.append({'reason': 'Lossless serialization of the existing explicit Boolean verdict',
                        'before': value, 'after': revised})
        value = revised
    limit = re.search(r'noun phrase of at most (\d+|one|two|three|four|five) words',
                      question.question, re.IGNORECASE)
    alias = re.fullmatch(r'(.+?)\s+\(([A-Z][A-Z0-9-]{1,9})\)(?:\s+level)?', value)
    if limit and alias:
        term, abbreviation = alias.groups()
        words = re.findall(r'\w+', term)
        maximum = {'one': 1, 'two': 2, 'three': 3, 'four': 4, 'five': 5}.get(limit[1].casefold())
        if maximum is None:
            maximum = int(limit[1])
        initials = ''.join(word[0] for word in words).upper()
        supported = any(term in fact.get('original_quote', '') for fact in result.get('facts', []))
        if initials == abbreviation and len(words) <= maximum and supported:
            changes.append({'reason': 'Select the exact source-supported expanded term; omit its redundant matching acronym and level descriptor under the declared noun-phrase limit',
                            'before': value, 'after': term})
            value = term
    if not changes:
        return result
    serialized = dict(result)
    serialized['submission'] = dict(submission, answer_value=value)
    serialized['lossless_task_serialization'] = changes
    return serialized
