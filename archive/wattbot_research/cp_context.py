"""Canonical building blocks for CP evidence placement.

These functions do not constitute a complete Frozen CP runtime. The caller
must supply the actual baseline request renderer, retrieved node identities,
R-v2 selection and authenticated visual receipt. No historical request or
research artifact is loaded by this module.
"""
import copy
import json
import re
from collections.abc import Callable, Mapping, Sequence

CUE = 'JSON Answer:'
MAX_WIRE_BYTES = 256_000
_REF = re.compile(r'\[ref_id=([A-Za-z0-9_.-]+)(?:;[^\]\n]*)?\]')
_BLOCK = re.compile(r'\s*\[ref_id=([A-Za-z0-9_.-]+)(?:;[^\]\n]*)?\].*?\[/ref_id=\1\]', re.S)


def _wire(request):
    return json.dumps(request, ensure_ascii=False).encode('utf-8')


def relocate_post_cue_evidence(request):
    """Move only complete, matching source-tag blocks before the final cue."""
    out = copy.deepcopy(request)
    msg = out['messages'][1]['content']
    if msg.count(CUE) != 1:
        raise ValueError('Expected exactly one JSON Answer cue')
    head, tail = msg.split(CUE)
    if not tail.strip():
        return out
    pos = 0
    while pos < len(tail):
        match = _BLOCK.match(tail, pos)
        if not match:
            if tail[pos:].strip():
                raise ValueError('Unrecognized post-cue content; refusing relocation')
            break
        pos = match.end()
    out['messages'][1]['content'] = head + tail + '\n\n' + CUE
    return out


def pack_cp_context(base_request: Mapping, *, recovered_spans: Sequence[Mapping], visual_record: Mapping):
    """Apply the historical R-v2/V1 append and placement transformation.

    ``recovered_spans`` must come from an authenticated implementation of the
    R-v2 selector; a missing visual receipt is never treated as an empty one.
    """
    if visual_record is None or not isinstance(visual_record, Mapping):
        raise ValueError('Explicit visual-stage receipt required')
    out = copy.deepcopy(dict(base_request))
    messages = out.get('messages')
    if not isinstance(messages, list) or len(messages) < 2 or not isinstance(messages[1].get('content'), str):
        raise ValueError('Expected native CP message structure')
    original = messages[1]['content']
    if original.count(CUE) != 1:
        raise ValueError('Expected exactly one native answer cue')
    current_bytes = len(_wire(out))
    if current_bytes > MAX_WIRE_BYTES:
        raise ValueError('Base request exceeds frozen wire limit')
    additions = []
    if recovered_spans:
        text = '\n\n'.join(
            f"[ref_id={s['document_id']}]\n(Selective recovery [{s['trigger']}]: {s['node_id']}, p.{s['page']})\n{s['text']}\n[/ref_id={s['document_id']}]"
            for s in recovered_spans)
        if current_bytes + len(text.encode('utf-8')) + 16 <= MAX_WIRE_BYTES:
            additions.append(text)
            current_bytes += len(text.encode('utf-8')) + 16
    if visual_record.get('v1_evidence'):
        fid = str(visual_record['figure_id'])
        doc = fid.split('::')[0]
        text = (f'[ref_id={doc}]\nV1 Comparative Visual Extraction ({fid}):\n'
                + json.dumps(visual_record['v1_evidence'], ensure_ascii=False)
                + f'\n[/ref_id={doc}]')
        if current_bytes + len(text.encode('utf-8')) + 16 <= MAX_WIRE_BYTES:
            additions.append(text)
    if additions:
        out['messages'][1]['content'] = original + '\n\n' + '\n\n'.join(additions)
    intermediate = out['messages'][1]['content']
    for span in recovered_spans:
        if f": {span['node_id']}, p." not in intermediate[len(original):]:
            raise ValueError('Selected recovery was not packed')
    if visual_record.get('v1_evidence') and f"V1 Comparative Visual Extraction ({visual_record['figure_id']}):" not in intermediate[len(original):]:
        raise ValueError('Visual evidence was not packed')
    out = relocate_post_cue_evidence(out)
    if len(_wire(out)) > MAX_WIRE_BYTES:
        raise ValueError('CP request exceeds frozen wire limit')
    before_refs, after_refs = set(_REF.findall(original)), set(_REF.findall(out['messages'][1]['content']))
    if before_refs - after_refs or not after_refs:
        raise ValueError('Visible evidence-source receipt invalid')
    return out


def construct_cp_from_runtime_inputs(*, question: str, answer_unit: str, retrieval: Mapping,
                                     render_base: Callable, recover: Callable,
                                     visual_record: Mapping):
    """Orchestrate injected fresh retrieval/render/recovery inputs, without saved requests.

    Provider implementations are deliberately injected: this is not yet a
    complete canonical profile and does not claim fresh-retrieval parity.
    """
    if not question or not isinstance(answer_unit, str) or not isinstance(retrieval, Mapping):
        raise ValueError('question, unit and retrieval receipt required')
    nodes = retrieval.get('visible_node_ids')
    if not isinstance(nodes, (list, tuple)):
        raise ValueError('visible-node receipt required')
    base_request = render_base(question, answer_unit, retrieval)
    try:
        message = base_request['messages'][1]['content']
        rendered_question = message.split('Question: ', 1)[1].split('\n\nContext:', 1)[0].strip()
        rendered_unit = json.loads(message.split('Additional info (JSON): ', 1)[1].split('\n', 1)[0])['answer_unit']
    except (KeyError, IndexError, TypeError, json.JSONDecodeError) as exc:
        raise ValueError('rendered request lacks question/unit binding') from exc
    if rendered_question != question or rendered_unit != answer_unit:
        raise ValueError('rendered question or unit mismatch')
    spans = recover(question, answer_unit, retrieval, base_request)
    if not isinstance(spans, (list, tuple)):
        raise ValueError('recovery must return selected spans')
    return pack_cp_context(base_request, recovered_spans=spans, visual_record=visual_record)


def pin_cp_flash_request(request: Mapping):
    """Apply the historically evaluated Wafer route to a CP generation body."""
    out = copy.deepcopy(dict(request))
    if (out.get('model') != 'deepseek/deepseek-v4.1-flash-1017'
            or out.get('temperature') != 0 or out.get('max_tokens') != 8192
            or out.get('reasoning') != {'effort': 'medium'}
            or out.get('stream') is not False or out.get('usage') != {'include': True}
            or out.get('provider') not in ({'allow_fallbacks': False},
                {'allow_fallbacks': False, 'only': ['wafer/us'],
                 'max_price': {'prompt': 0.036, 'completion': 0.5, 'request': 0}})):
        raise ValueError('Frozen CP generation or provider contract mismatch')
    out['provider'] = {'allow_fallbacks': False, 'only': ['wafer/us'],
                       'max_price': {'prompt': 0.036, 'completion': 0.5, 'request': 0}}
    return out
