"""Lossless task serialization without inferring new scientific facts."""
import re
from wattbot.corpus.store import clean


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


def _serialize_answer(question, result, *, preserve_full_entity_identifier=False):
    submission = result['submission']
    value = submission['answer_value'].strip()
    changes = []
    if result.get('answer_type') == 'categorical':
        entity_question = re.search(r'\bwhich\b.*\b(?:accelerator|gpu|device|model)\b', question.question, re.I)
        identifiers = list(dict.fromkeys(re.findall(r'\b[A-Z][A-Za-z-]*\d+(?:\.\d+)?[A-Za-z0-9-]*(?![\w.])', value)))
        supported = any(clean(value) in clean(fact.get('original_quote', '')) for fact in result.get('facts', []))
        if (not preserve_full_entity_identifier and entity_question and len(identifiers) == 1 and
                supported and value != identifiers[0]):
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
    shortened = _declared_noun_phrase(value, question, result.get('facts', []))
    if shortened != value:
        changes.append({'reason': 'Select the exact source-supported expanded term; omit its redundant matching acronym and level descriptor under the declared noun-phrase limit',
                        'before': value, 'after': shortened})
        value = shortened
    if not changes:
        return result
    serialized = dict(result)
    serialized['submission'] = dict(submission, answer_value=value)
    serialized['lossless_task_serialization'] = changes
    return serialized


def serialize_answer(question, result):
    """Submitted-candidate serializer. Keep its existing behavior unchanged."""
    return _serialize_answer(question, result)


_ANSWER_STOPWORDS = {
    'a', 'an', 'and', 'are', 'as', 'at', 'be', 'by', 'do', 'does', 'for',
    'from', 'in', 'is', 'it', 'of', 'on', 'or', 'the', 'to', 'was', 'were',
    'which', 'who', 'with',
}


def _exact_word_phrase_present(text, phrase):
    pieces = phrase.split()
    if not pieces:
        return False
    pattern = r'(?<!\w)' + r'\s+'.join(re.escape(piece) for piece in pieces) + r'(?!\w)'
    return bool(re.search(pattern, text, re.IGNORECASE))


def _unique_source_supported_question_phrase(question_text, answer_value, facts):
    """Find a uniquely longest question phrase copied in answer and source.

    This is a conservative formatting aid for categorical slots: a returned
    phrase must be present verbatim (apart from whitespace/case) in the
    question, the current answer, and an authoritative proof fact. It does not
    mine explanation prose or infer synonyms.
    """
    question_tokens = list(re.finditer(r"[\w]+(?:['’][\w]+)?", question_text, re.UNICODE))
    source_quotes = [fact.get('original_quote', '') for fact in facts
                     if isinstance(fact, dict) and isinstance(fact.get('original_quote'), str)]
    for width in range(min(12, len(question_tokens)), 1, -1):
        candidates = {}
        for start in range(len(question_tokens) - width + 1):
            window = question_tokens[start:start + width]
            content_words = [token.group().casefold() for token in window
                             if token.group().casefold() not in _ANSWER_STOPWORDS]
            if len(content_words) < 2:
                continue
            phrase = question_text[window[0].start():window[-1].end()]
            if (not _exact_word_phrase_present(answer_value, phrase) or
                    not any(_exact_word_phrase_present(quote, phrase) for quote in source_quotes)):
                continue
            candidates.setdefault(' '.join(content_words), phrase)
        if len(candidates) == 1:
            return next(iter(candidates.values()))
        if candidates:
            # Equal-length alternatives are ambiguous; do not shorten.
            return None
    return None


def serialize_semantic_candidate_answer(question, result):
    """Experimental B-only serialization from source-verified proof facts.

    The submitted candidate keeps ``serialize_answer`` unchanged. This path
    preserves complete source-supported identifiers and only compacts a
    categorical value to an unambiguous exact phrase shared by the question,
    answer and authoritative proof source.
    """
    serialized = _serialize_answer(question, result, preserve_full_entity_identifier=True)
    if (serialized.get('answer_type') != 'categorical' or
            not isinstance(serialized.get('submission'), dict) or
            not isinstance(serialized.get('facts'), list)):
        return serialized
    value = serialized['submission'].get('answer_value')
    if not isinstance(value, str) or not value.strip():
        return serialized
    phrase = _unique_source_supported_question_phrase(
        question.question, value, serialized['facts'])
    if phrase is None or phrase.strip() == value.strip():
        return serialized
    compacted = dict(serialized)
    compacted['submission'] = dict(serialized['submission'], answer_value=phrase.strip())
    changes = list(serialized.get('lossless_task_serialization', ()))
    changes.append({'reason': 'Select the uniquely longest exact categorical phrase shared by the question, answer, and verified source fact',
                    'before': value, 'after': phrase.strip()})
    compacted['lossless_task_serialization'] = changes
    return compacted


def _declared_noun_phrase(value, question, facts):
    """Apply only the explicit source-backed acronym/word-limit contract."""
    limit = re.search(r'noun phrase of at most (\d+|one|two|three|four|five) words',
                      question.question, re.IGNORECASE)
    alias = re.fullmatch(r'(.+?)\s+\(([A-Z][A-Z0-9-]{1,9})\)(?:\s+level)?', value)
    if not limit or not alias:
        return value
    term, abbreviation = alias.groups()
    words = re.findall(r'\w+', term)
    maximum = {'one': 1, 'two': 2, 'three': 3, 'four': 4, 'five': 5}.get(limit[1].casefold())
    if maximum is None:
        maximum = int(limit[1])
    initials = ''.join(word[0] for word in words).upper()
    supported = any(term in fact.get('original_quote', '') for fact in facts)
    return term if initials == abbreviation and len(words) <= maximum and supported else value


def serialize_proof_answer_value(question, result):
    """Preserve the accepted proof answer, except explicit lossless schema formatting.

    Categorical values are not mined or shortened from overlapping question/source
    phrases. The sole categorical formatting is an exact source-backed acronym
    expansion required by an explicit noun-phrase word limit.
    """
    submission = result.get('submission')
    if not isinstance(submission, dict):
        return result
    value = submission.get('answer_value')
    if not isinstance(value, str):
        return result
    revised = value.strip()
    changes = []
    if result.get('answer_type') == 'categorical':
        shortened = _declared_noun_phrase(revised, question, result.get('facts', []))
        if shortened != revised:
            changes.append({'reason': 'Meet explicit noun-phrase limit using the exact source-supported expansion of a redundant acronym',
                            'before': revised, 'after': shortened})
            revised = shortened
    if (re.match(r'^\s*true\s+or\s+false\b', question.question, re.IGNORECASE) and
            revised.casefold() in {'true', 'false'}):
        normalized = '1' if revised.casefold() == 'true' else '0'
        if normalized != revised:
            changes.append({'reason': 'Lossless serialization of the explicit Boolean verdict',
                            'before': revised, 'after': normalized})
            revised = normalized
    if revised == value:
        return result
    serialized = dict(result)
    serialized['submission'] = dict(submission, answer_value=revised)
    if changes:
        serialized['lossless_task_serialization'] = changes
    return serialized


def serialize_explicit_boolean_answer(question, result, *, allow_embedded_boolean_type=False):
    """Normalize only an explicit Boolean verdict for the official 1/0 slot.

    The default preserves the historical start-of-question classification.
    Isolated answer-contract experiments may opt into recognizing an explicit
    ``True or False:`` marker after a question preamble.
    """
    pattern = (r'\btrue\s+or\s+false\s*:' if allow_embedded_boolean_type else
               r'^\s*true\s+or\s+false\b')
    if not re.search(pattern, question.question, re.IGNORECASE):
        return result
    submission = result.get('submission')
    if not isinstance(submission, dict):
        return result
    value = submission.get('answer_value')
    if not isinstance(value, str) or value.strip().casefold() not in {'true', 'false'}:
        return result
    normalized_value = value.strip().casefold()
    serialized = dict(result)
    serialized['submission'] = dict(submission,
        answer_value='1' if normalized_value == 'true' else '0')
    serialized['lossless_task_serialization'] = [{'reason': 'Normalize explicit Boolean verdict to the official 1/0 answer slot',
        'before': value, 'after': serialized['submission']['answer_value']}]
    return serialized


def serialize_runtime_answer(question, result, *, semantic_candidate=False,
                             proof_answer_value_preservation=False):
    """Route final formatting by profile while keeping candidate as the default."""
    if semantic_candidate and proof_answer_value_preservation:
        raise ValueError('Select one answer serialization mode')
    if proof_answer_value_preservation:
        return serialize_proof_answer_value(question, result)
    if semantic_candidate:
        return serialize_semantic_candidate_answer(question, result)
    return serialize_answer(question, result)
