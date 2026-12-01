"""Citation-only, fail-closed host lock. No built-in semantic verifier or gold access.

Verifier is trusted host code, not a model-provided status. With no verifier all
edits are unresolved and the original response is returned. The verifier must
judge the full available occurrences for removal, not merely a retrieved packet.
"""
from copy import deepcopy
import hashlib,json,re
_TAG=re.compile(r'\[ref_id=([A-Za-z0-9_.-]+)(?:;[^\]\n]*)?\]')

def _segments(message):
    cue='JSON Answer:'; marker='\n\nReturn STRICT JSON'; context='\n\nContext:'
    if message.count(cue)!=1 or message.count(marker)!=1 or message.count(context)!=1:
        raise ValueError('ambiguous prompt boundary')
    a=message.index(context)+len(context);b=message.index(marker);c=message.index(cue)
    if not a<b<c or message[c+len(cue):].strip():raise ValueError('unexpected context, instructions or answer cue')
    return a,b,c


def _digest(text):return hashlib.sha256(text.encode('utf-8')).hexdigest()

def build_packet(request, raw_response, question, unit, *, parse_native_answer):
    """Preserve all visible evidence; no gold/answer-based filtering.

    Source occurrences are bounded by the next visible source tag or the end of
    the user message. Presence or literal matching is not semantic support.
    """
    msg=request['messages'][1]['content']
    if not isinstance(msg,str) or 'Context:' not in msg or 'JSON Answer:' not in msg:raise ValueError('invalid context')
    original=json.loads(raw_response)
    if not isinstance(original,dict) or not {'answer_value','answer','explanation','ref_id'} <= set(original):raise ValueError('invalid output')
    parsed=parse_native_answer(raw_response,question,unit,deterministic_v2=True)
    a,b,c=_segments(msg); actual_question=msg.split('Question: ',1)[1].split('\n\nContext:',1)[0].strip()
    actual_unit=json.loads(msg.split('Additional info (JSON): ',1)[1].split('\n',1)[0])['answer_unit']
    if actual_question!=question or actual_unit!=unit:raise ValueError('question or unit binding mismatch')
    occ=[]
    for lo,hi in ((a,b),(b,c)):
        region=msg[lo:hi];matches=list(_TAG.finditer(region))
        for i,m in enumerate(matches):
            end=matches[i+1].start() if i+1<len(matches) else len(region)
            text=region[m.start():end];occ.append({'source_id':m.group(1),'occurrence':len(occ)+1,'text':text,'sha256':_digest(text)})
    if msg.count('[ref_id=')!=len(occ):raise ValueError('unrecognized source tags')
    if not occ:raise ValueError('no visible sources')
    return {'question':question,'answer':original['answer'],'answer_value':original['answer_value'],
            'unit':unit,'explanation':original['explanation'],'original_ref_id':deepcopy(original['ref_id']),
            'abstention':parsed['answer_value']=='is_blank','occurrences':occ,
            'context_sha256':_digest(msg),'note':'full evidence is candidate-neutral; lexical match is not entailment'}

REF_TAG_RE = re.compile(r'\[ref_id=[^\]]+\]')
NUM_RE = re.compile(r'\d[\d,]*(?:\.\d+)?')
HYPHEN_BREAK_RE = re.compile(r'-\s*\n\s*')

def _strip_ref(text):
    return REF_TAG_RE.sub('', str(text or '')).strip()

def _norm(text):
    s = _strip_ref(text)
    s = HYPHEN_BREAK_RE.sub('', s)
    return re.sub(r'\s+', ' ', s).strip().lower()

def _norm_raw(text):
    return re.sub(r'\s+', ' ', _strip_ref(text)).strip().lower()

def _num_norm(s):
    s2 = s.replace(',', '')
    if '.' in s2:
        s2 = s2.rstrip('0').rstrip('.')
    return s2

def _content_tokens(text):
    return [t for t in re.findall(r'[a-z0-9]+', text) if len(t) > 1 or t.isdigit()]

def _is_text_grounded(needle, haystack, min_overlap=0.60, check_numbers=True):
    n_norm, h_norm = _norm(needle), _norm(haystack)
    n_raw, h_raw = _norm_raw(needle), _norm_raw(haystack)
    if not n_norm or not h_norm:
        return False, 'empty text'
    if check_numbers:
        n_nums = NUM_RE.findall(n_norm)
        if n_nums:
            h_nums = {_num_norm(x) for x in NUM_RE.findall(h_norm)} | {_num_norm(x) for x in NUM_RE.findall(h_raw)}
            if any(_num_norm(x) not in h_nums for x in n_nums):
                return False, 'numeric value not grounded'
    if n_norm in h_norm or n_raw in h_raw:
        return True, ''
    n_toks = _content_tokens(n_norm)
    if not n_toks:
        return False, 'no content tokens'
    h_toks = set(_content_tokens(h_norm)) | set(_content_tokens(h_raw))
    overlap = sum(1 for t in n_toks if t in h_toks) / len(n_toks)
    if overlap < min_overlap:
        return False, f'low token overlap ({overlap:.2f})'
    return True, ''

def _coerce_occurrence(val):
    if isinstance(val, bool):
        return None
    if isinstance(val, int):
        return val
    if isinstance(val, str) and val.strip().isdigit():
        return int(val.strip())
    return None

def apply_citation_proposal(request, raw_response, question, unit, proposal, verifier=None, metadata_index=None, *, parse_native_answer, validate_and_ground_citations):
    """Return (JSON response, receipt). Isolates invalid ops; fails closed on lock/grounding errors."""
    receipt = {'changed': False, 'status': 'unchanged', 'operations': [], 'rejected_operations': []}
    try:
        packet = build_packet(request, raw_response, question, unit, parse_native_answer=parse_native_answer)
        original = json.loads(raw_response)
        if not isinstance(proposal, dict) or set(proposal) != {'operations'} or not isinstance(proposal['operations'], list):
            raise ValueError('invalid proposal shape')
        refs = original['ref_id']
        if packet['abstention']:
            if proposal['operations']:
                raise ValueError('abstention locked')
            return raw_response, receipt
        if not isinstance(refs, list) or any(not isinstance(r, str) for r in refs) or len(set(refs)) != len(refs):
            raise ValueError('citation representation unsupported')

        refs = list(refs)
        byid = {x['occurrence']: x for x in packet['occurrences']}
        visible_sources = {x['source_id'] for x in packet['occurrences']}
        locked_text = str(original.get('answer', '')) + '\n' + str(original.get('explanation', ''))
        seen = set()

        def _reject_op(idx, op, reason):
            receipt['rejected_operations'].append({
                'index': idx,
                'operation': op.get('operation') if isinstance(op, dict) else None,
                'source_id': op.get('source_id') if isinstance(op, dict) else None,
                'reason': reason,
            })

        for idx, op in enumerate(proposal['operations']):
            if not isinstance(op, dict) or op.get('operation') not in {'KEEP', 'ADD', 'REMOVE'}:
                _reject_op(idx, op, 'unknown operation')
                continue
            typ = op['operation']
            expected = {'operation', 'source_id'} if typ == 'KEEP' else {'operation', 'source_id', 'claim', 'evidence', 'justification'}
            if set(op) != expected:
                _reject_op(idx, op, 'unexpected fields')
                continue
            src = op['source_id']
            if not isinstance(src, str) or src not in visible_sources or src in seen:
                _reject_op(idx, op, 'unknown or repeated source')
                continue
            seen.add(src)
            if typ == 'KEEP':
                if src not in refs:
                    _reject_op(idx, op, 'cannot keep absent citation')
                    continue
                receipt['operations'].append({'operation': typ, 'source_id': src})
                continue

            ev = op['evidence']
            claim = op['claim']
            just = op['justification']
            if not isinstance(claim, str) or not claim.strip() or not isinstance(just, str) or not just.strip():
                _reject_op(idx, op, 'claim or justification missing')
                continue
            ok_claim, why_claim = _is_text_grounded(claim, locked_text, min_overlap=0.55, check_numbers=True)
            if not ok_claim:
                _reject_op(idx, op, f'claim not grounded in locked response ({why_claim})')
                continue
            if not isinstance(ev, dict) or set(ev) != {'occurrence', 'quote'}:
                _reject_op(idx, op, 'invalid evidence')
                continue
            occ_id = _coerce_occurrence(ev.get('occurrence'))
            quote = ev.get('quote')
            if occ_id is None or not isinstance(quote, str) or not quote.strip():
                _reject_op(idx, op, 'invalid evidence')
                continue
            item = byid.get(occ_id)
            if item is None or item['source_id'] != src:
                _reject_op(idx, op, 'unauthenticated occurrence')
                continue
            ok_quote, why_quote = _is_text_grounded(quote, item['text'], min_overlap=0.60, check_numbers=True)
            if not ok_quote:
                _reject_op(idx, op, f'unauthenticated evidence ({why_quote})')
                continue
            if (typ == 'ADD' and src in refs) or (typ == 'REMOVE' and src not in refs):
                _reject_op(idx, op, 'invalid citation edit')
                continue
            if not isinstance(metadata_index, dict) or src not in metadata_index:
                _reject_op(idx, op, 'unverified source metadata')
                continue

            ev_clean = {'occurrence': occ_id, 'quote': quote}
            verdict = verifier(typ, src, claim, packet, ev_clean) if verifier else 'UNRESOLVED'
            if verdict != ('SUPPORTED' if typ == 'ADD' else 'UNSUPPORTED'):
                _reject_op(idx, op, 'unverified semantic attribution')
                continue
            if typ == 'REMOVE':
                refs.remove(src)
            else:
                refs.append(src)
            receipt['operations'].append({'operation': typ, 'source_id': src, 'verdict': verdict})

        if not refs:
            raise ValueError('nonblank answer cannot lose all citations')
        if refs == original['ref_id']:
            if receipt['rejected_operations']:
                receipt['status'] = 'rejected'
                receipt['reason'] = receipt['rejected_operations'][0]['reason']
            return raw_response, receipt

        if not isinstance(metadata_index, dict) or any(r not in metadata_index or r not in visible_sources for r in refs):
            raise ValueError('final citation not visible or absent from metadata')
        updated = deepcopy(original)
        updated['ref_id'] = refs
        if {k: v for k, v in updated.items() if k != 'ref_id'} != {k: v for k, v in original.items() if k != 'ref_id'}:
            raise ValueError('answer lock violation')
        result = json.dumps(updated, ensure_ascii=False)
        old = parse_native_answer(raw_response, question, unit, deterministic_v2=True)
        new = parse_native_answer(result, question, unit, deterministic_v2=True)
        if {k: v for k, v in old.items() if k not in {'ref_id', 'ref_url', 'supporting_materials'}} != {k: v for k, v in new.items() if k not in {'ref_id', 'ref_url', 'supporting_materials'}}:
            raise ValueError('parsed lock violation')
        _, grounding = validate_and_ground_citations(new, visible_refs=visible_sources, metadata_index=metadata_index)
        if grounding.get('dropped_unknown') or grounding.get('dropped_out_of_context') or grounding.get('kept') != refs:
            raise ValueError('final citation grounding failed')

        receipt.update(changed=True, status='applied')
        return result, receipt
    except Exception as e:
        return raw_response, {'changed': False, 'status': 'rejected', 'reason': str(e), 'operations': [], 'rejected_operations': receipt['rejected_operations']}
