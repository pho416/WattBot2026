"""Exact adaptive E5 selection, independent of providers and gold labels."""
from collections import Counter
from collections.abc import Mapping, Sequence


def select_exact_adaptive_e5(samples: Sequence[Mapping]):
    """Stop on the first exact third vote; otherwise fall back after five.

    Samples are intact caller-owned response records with a parsed answer_value.
    The selected record is returned unchanged, including its original citations.
    """
    counts = Counter()
    values = []
    for index, sample in enumerate(samples[:5]):
        parsed = sample.get('parsed')
        if not isinstance(parsed, Mapping) or not isinstance(parsed.get('answer_value'), str):
            raise ValueError('sample must contain a parsed string answer_value')
        value = parsed['answer_value']
        values.append(value)
        counts[value] += 1
        if counts[value] == 3:
            selected_index = values.index(value)
            return {'status': 'selected', 'reason': 'three_exact_votes',
                    'selected_index': selected_index, 'used': index + 1,
                    'selected': samples[selected_index]}
    if len(samples) >= 5:
        return {'status': 'selected', 'reason': 'fallback_first',
                'selected_index': 0, 'used': 5, 'selected': samples[0]}
    return {'status': 'needs_more', 'reason': 'no_quorum',
            'selected_index': None, 'used': len(samples), 'selected': None}
