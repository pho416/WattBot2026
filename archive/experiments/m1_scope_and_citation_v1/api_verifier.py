"""Opt-in, offline-only citation-verifier packet and proposal adapter."""
import json
import re
from experiments.m1_scope_and_citation_v1.citation_lock import NUM_RE, _num_norm

CITATION_VERIFIER_SYSTEM = '''The answer and explanation are LOCKED. Do not rewrite them or output answer fields. Output ONLY JSON: {"operations": [...]}.
Each operation has operation (KEEP, ADD, or REMOVE), source_id, and verdict (SUPPORTED, UNSUPPORTED, or UNRESOLVED). For ADD or REMOVE also include claim (a short phrase from the locked answer or explanation), evidence ({"occurrence": int, "quote": "short verbatim excerpt from that occurrence"}), and justification.
REMOVE with verdict UNSUPPORTED only after inspecting all occurrences of that cited source and finding it either reports an incompatible entity, metric, statistical role, or measurement scope relative to the locked claim, or contributes no claim, operand, conversion factor, or reused original measurement to the locked answer or explanation. Never remove a source supplying an auxiliary operand, conversion factor, or authenticated original measurement reused in the calculation. If uncertain, emit KEEP.
ADD with verdict SUPPORTED only if an uncited occurrence directly supplies a claim, operand, or authenticated original measurement already used in the locked answer or explanation. Never add bibliography-only fragments or merely topical sources. If uncertain, do not add.'''

def _numbers(text):
    # Single-digit integers are excluded as trivial, while decimals are retained.
    return {_num_norm(n) for n in NUM_RE.findall(str(text)) if len(n.replace(',', '').replace('.', '')) >= 2 or '.' in n}

def _mentioned(source_id, text):
    text = text.casefold()
    if source_id.casefold() in text:
        return True
    match = re.fullmatch(r'([a-z]+)(\d{4})[a-z]?', source_id.casefold())
    if not match:
        return False
    author, year = match.groups()
    return bool(re.search(r'\b' + re.escape(author) + r'\b[^\n]{0,40}\b' + year + r'\b', text))

def build_compact_verifier_packet(packet, max_uncited_occurrences=16):
    if not isinstance(max_uncited_occurrences, int) or isinstance(max_uncited_occurrences, bool) or max_uncited_occurrences < 0:
        raise ValueError('invalid uncited occurrence limit')
    refs = packet['original_ref_id']
    if refs == 'is_blank':
        refs = []
    if not isinstance(refs, list) or any(not isinstance(s, str) for s in refs):
        raise ValueError('invalid original citations')
    cited = set(refs)
    occurrences = packet['occurrences']
    numbers = _numbers(str(packet['answer_value']) + ' ' + str(packet['explanation']))
    mention_text = str(packet['explanation']) + '\n' + '\n'.join(o['text'] for o in occurrences if o['source_id'] in cited)
    selected, uncited = [], 0
    for o in occurrences:
        if o['source_id'] in cited:
            selected.append(o.copy())
        elif uncited < max_uncited_occurrences and (numbers & _numbers(o['text']) or _mentioned(o['source_id'], mention_text)):
            selected.append(o.copy()); uncited += 1
    return {k: packet[k] for k in ('question','answer','answer_value','unit','explanation','original_ref_id','abstention')} | {'occurrences': selected}

def parse_citation_proposal(raw_text):
    if not isinstance(raw_text, str):
        raise ValueError('proposal must be text')
    s = raw_text.strip()
    m = re.fullmatch(r'```(?:json)?\s*([\s\S]*?)\s*```', s, re.I)
    if m:
        s = m.group(1)
    obj = json.loads(s)
    if not isinstance(obj, dict) or set(obj) != {'operations'} or not isinstance(obj['operations'], list):
        raise ValueError('invalid proposal shape')
    clean, verdicts = [], {}
    for op in obj['operations']:
        if not isinstance(op, dict) or op.get('operation') not in {'KEEP','ADD','REMOVE'} or not isinstance(op.get('source_id'), str) or not op['source_id']:
            raise ValueError('invalid operation')
        typ = op['operation']; expected = {'operation','source_id','verdict'} | (set() if typ == 'KEEP' else {'claim','evidence','justification'})
        if set(op) != expected or op['verdict'] not in {'SUPPORTED','UNSUPPORTED','UNRESOLVED'}:
            raise ValueError('invalid operation fields')
        if typ != 'KEEP':
            ev = op['evidence']
            if not isinstance(op['claim'], str) or not op['claim'].strip() or not isinstance(op['justification'], str) or not op['justification'].strip() or not isinstance(ev, dict) or set(ev) != {'occurrence','quote'} or type(ev['occurrence']) is not int or not isinstance(ev['quote'], str) or not ev['quote'].strip():
                raise ValueError('invalid evidence or claim')
        key = (typ, op['source_id'])
        if key in verdicts:
            raise ValueError('duplicate operation')
        verdicts[key] = op['verdict']; clean.append({k:v for k,v in op.items() if k != 'verdict'})
    return {'operations': clean}, verdicts

def make_parsed_verifier(verdicts_by_source):
    def verifier(typ, src, claim, packet, ev):
        return verdicts_by_source.get((typ, src), 'UNRESOLVED')
    return verifier
