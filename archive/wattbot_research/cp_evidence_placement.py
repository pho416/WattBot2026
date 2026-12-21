"""Evidence placement fix (deterministic, no LLM call): evidence blocks that the post-pack stages (selective recovery, visual RAFR) appended
AFTER the answer-format contract ("Return STRICT JSON ...") are moved, verbatim and in their original order, to the end of the Context block,
i.e. immediately before the contract. Nothing is added, removed or reworded; the contract and the closing "JSON Answer:" stay last."""
from __future__ import annotations

import copy
import re

_CONTRACT = '\n\nReturn STRICT JSON'
_BLOCK = re.compile(r'\[ref_id=[A-Za-z0-9_.-]+(?:;[^\]\n]*)?\].*?(?=\n*\[ref_id=[A-Za-z0-9_.-]+(?:;[^\]\n]*)?\]|\n*JSON Answer:\s*$|\Z)', re.S)


def relocate_trailing_evidence(request: dict):
    """-> (request', receipt). request' is the same object when nothing needs moving."""
    msg = request['messages'][1]['content']
    i = msg.find(_CONTRACT)
    if i < 0:
        return request, {'status': 'skipped', 'reason': 'no contract marker'}
    head, tail = msg[:i], msg[i:]
    j = tail.find('[ref_id=')
    if j < 0:
        return request, {'status': 'no_change', 'moved_blocks': 0}
    end = tail.rfind('JSON Answer:')
    if end < j:
        return request, {'status': 'skipped', 'reason': 'unexpected layout'}
    contract, evidence, closing = tail[:j].rstrip('\n'), tail[j:end].strip('\n'), tail[end:]
    blocks = [b.strip('\n') for b in _BLOCK.findall(evidence)]
    if not blocks or sum(len(b) for b in blocks) < len(evidence.replace('\n', '')) * 0.98 - 5:
        # verbatim check: the parsed blocks must cover the evidence text (ignoring newlines)
        if ''.join(blocks).replace('\n', '') != evidence.replace('\n', ''):
            return request, {'status': 'skipped', 'reason': 'evidence not parseable verbatim'}
    out = copy.deepcopy(request)
    out['messages'][1]['content'] = head + ''.join('\n---\n' + b for b in blocks) + contract + '\n\n' + closing
    return out, {'status': 'moved', 'moved_blocks': len(blocks), 'moved_chars': sum(len(b) for b in blocks)}
