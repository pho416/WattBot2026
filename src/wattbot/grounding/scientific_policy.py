"""Conservative native-term preservation for broader categorical rewrites."""
import re

from wattbot.common import reference_ids


def preserve_categorical_scope(result, native):
    if result.get('answer_type') != 'categorical' or native.get('status') != 'answer':
        return result
    original = native['submission']['answer_value'].strip()
    revised = result['submission']['answer_value'].strip()
    old_tokens = re.findall(r'\w+', original.casefold())
    new_tokens = re.findall(r'\w+', revised.casefold())
    if (not old_tokens or len(new_tokens) <= len(old_tokens) or
            not any(new_tokens[index:index + len(old_tokens)] == old_tokens
                    for index in range(len(new_tokens) - len(old_tokens) + 1))):
        return result
    refs = set(reference_ids(native['submission']['ref_id']))
    phrase = re.compile(r'(?<!\w)' + re.escape(original) + r'(?!\w)', re.IGNORECASE)
    supported = [fact for fact in result.get('facts', []) if fact['doc_id'] in refs and
                 phrase.search(fact['original_quote'])]
    if not supported:
        return result
    guarded = dict(result)
    guarded.update(submission=native['submission'], status=native['status'], facts=[],
        verification='native_categorical_scope_fallback',
        categorical_scope_guard={'reason': 'A proof-valid categorical rewrite strictly expands an already source-supported native term. Preserve the native scoped answer instead of claiming semantic entailment.',
            'original_native_term': original, 'rejected_term': revised,
            'rejected_scientific_submission': result['submission'],
            'rejected_scientific_facts': result.get('facts', []),
            'native_answer_remains_semantically_unverified': True})
    return guarded
