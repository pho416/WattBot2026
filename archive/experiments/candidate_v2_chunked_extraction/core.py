"""Lossless source chunks and conservative validated Map/Reduce assembly.

No model calls. Unknown multimodal bindings, excessive chunks, malformed maps,
or unsafe reduce serialization return the exact original request as fallback.
"""
import copy,hashlib,json,re
from collections import OrderedDict
from repro.post_oracle.evidence_prioritization_segmented import _segments,_TAG
from outputs.research.qwen_continuous_signal_audit_20261129.offline_policy import _parse_main
from experiments.candidate_v2_chunked_extraction.prompts import MAP_SYSTEM, REDUCE_INSTRUCTION

TARGET_PROXY=5000
MAX_CHUNKS=64
BYPASS_PROXY=4000
MAX_OVERSIZED_SOURCE_PROXY=32000
FIELDS={'block_ids','source_id','value_or_claim','target_entity','metric_and_role','qualifiers_and_boundaries','timeframe','verbatim_excerpt'}
TABLE=re.compile(r'(?im)^\s*\|.*\||\btable\b|<table\b|\[table\b')
TABLE_NEIGHBOR=re.compile(r'(?im)\b(caption|header|footnote|note:|notes:|source:)\b')

def sha(s):return hashlib.sha256(s.encode('utf8')).hexdigest()
def tokens(s):return len(re.findall(r'\w+|[^\w\s]',s,re.UNICODE))
class UnsafeStructure(ValueError):pass

def extract(request):
    if not isinstance(request,dict) or not isinstance(request.get('messages'),list) or len(request['messages'])!=2:raise UnsafeStructure('unsupported message structure')
    if any(not isinstance(m.get('content'),str) for m in request['messages']):raise UnsafeStructure('unbound multimodal attachment: fallback')
    m=request['messages'][1]['content'];a,b,c=_segments(m);_parse_main(m)
    # Preserve and hash the complete input; never infer image ownership.
    if re.search(r'data:image/|!\[[^\]]*\]\(|<img\b|"image_url"',m,re.I):raise UnsafeStructure('unbound image marker: fallback')
    blocks=[];prefixes=[];key=sha(json.dumps(request,sort_keys=True,ensure_ascii=False,separators=(',',':')))
    for region,(lo,hi) in enumerate(((a,b),(b,c))):
        s=m[lo:hi];matches=list(_TAG.finditer(s));prefix=s[:matches[0].start()] if matches else s;prefixes.append(prefix)
        if region==0 and prefix.strip():raise UnsafeStructure('untagged main evidence')
        for i,match in enumerate(matches):
            end=matches[i+1].start() if i+1<len(matches) else len(s);raw=s[match.start():end];ordinal=len(blocks)+1
            bid=sha(key+'|'+str(region)+'|'+str(ordinal)+'|'+sha(raw))
            blocks.append({'block_id':bid,'source_id':match.group(1),'region':'main' if region==0 else 'supplemental','occurrence':ordinal,'region_occurrence':i+1,'text':raw,'proxy_tokens':tokens(raw),'attachments':[],'table_marked':bool(TABLE.search(raw))})
    if m.count('[ref_id=')!=len(blocks):raise UnsafeStructure('unrecognized or out-of-region source tag')
    return {'request':request,'blocks':blocks,'segments':(a,b,c),'prefixes':prefixes,'context_sha256':sha(m),'proxy_tokens':sum(x['proxy_tokens'] for x in blocks)}

def chunk(request):
    try:
        data=extract(request); blocks=data['blocks'];
        if not blocks:raise UnsafeStructure('empty source context')
        if data['proxy_tokens']<=BYPASS_PROXY:return {'status':'BYPASS_ORIGINAL_CP','reason':'short context','blocks':blocks,'chunks':[],'source_context':data}
        groups=OrderedDict()
        for x in blocks:groups.setdefault((x['region'],x['source_id']),[]).append(x)
        # First-fit deterministic bins, preserving whole source/region groups.
        bins=[]
        for (region,source),group in groups.items():
            n=sum(v['proxy_tokens'] for v in group)
            if n>MAX_OVERSIZED_SOURCE_PROXY:raise UnsafeStructure('oversized source group')
            # Preserve marked tables conservatively as a complete source group.
            parts=[]
            if n<=TARGET_PROXY or any(v['table_marked'] for v in group):parts=[group]
            else:
                part=[]; size=0
                for v in group:
                    if v['proxy_tokens']>MAX_OVERSIZED_SOURCE_PROXY:raise UnsafeStructure('oversized indivisible block')
                    if part and size+v['proxy_tokens']>TARGET_PROXY:parts.append(part);part=[];size=0
                    part.append(v);size+=v['proxy_tokens']
                if part:parts.append(part)
            for part in parts:
                size=sum(v['proxy_tokens'] for v in part)
                target=next((x for x in bins if x['region']==region and x['proxy_tokens']+size<=TARGET_PROXY),None)
                if target is None:
                    target={'region':region,'blocks':[],'proxy_tokens':0};bins.append(target)
                target['blocks'].extend(part);target['proxy_tokens']+=size
        chunks=[]
        for item in bins:
            part=item['blocks'];count=item['proxy_tokens']
            chunks.append({'chunk_id':sha('|'.join(v['block_id'] for v in part)), 'source_ids':list(dict.fromkeys(v['source_id'] for v in part)), 'region':item['region'],'block_ids':[v['block_id'] for v in part],'proxy_tokens':count,'over_target':count>TARGET_PROXY,'blocks':part})
        if len(chunks)==1:return {'status':'BYPASS_ORIGINAL_CP','reason':'one chunk','blocks':blocks,'chunks':[],'source_context':data}
        if len(chunks)>MAX_CHUNKS:raise UnsafeStructure('too many chunks: fallback')
        flattened=[v['block_id'] for c in chunks for v in c['blocks']]
        if len(flattened)!=len(blocks) or set(flattened)!={v['block_id'] for v in blocks}:raise UnsafeStructure('coverage failed')
        return {'status':'READY_OFFLINE','blocks':blocks,'chunks':chunks,'source_context':data}
    except (UnsafeStructure,ValueError,KeyError,IndexError,TypeError) as e:return {'status':'FALLBACK_ORIGINAL_CP','reason':str(e),'request':request}

def make_map_request(request,chunk_obj):
    """Construct one text-only Map request using the frozen provider config."""
    data=extract(request); known={v['block_id']:v for v in data['blocks']}
    if not chunk_obj.get('block_ids') or any(i not in known for i in chunk_obj['block_ids']):raise UnsafeStructure('unbound Map block')
    if len(set(chunk_obj['block_ids']))!=len(chunk_obj['block_ids']):raise UnsafeStructure('duplicate Map block')
    text=request['messages'][1]['content'];question=text.split('Question: ',1)[1].split('\n\nContext:',1)[0].strip()
    payload={'question':question,'blocks':[{'block_id':i,'source_id':known[i]['source_id'],'text':known[i]['text']} for i in chunk_obj['block_ids']]}
    out=copy.deepcopy(request);out['messages']=[{'role':'system','content':MAP_SYSTEM},{'role':'user','content':json.dumps(payload,ensure_ascii=False)}]
    return out

REF_TAG_RE = re.compile(r'\[ref_id=[^\]]+\]')
NUM_RE = re.compile(r'\d[\d,]*(?:\.\d+)?')

def _strip_ref(s):
    return REF_TAG_RE.sub('', s).strip()

def _norm(s):
    return re.sub(r'\s+', ' ', _strip_ref(s)).strip().lower()

def _num_norm(s):
    s2 = s.replace(',', '')
    if '.' in s2:
        s2 = s2.rstrip('0').rstrip('.')
    return s2

def _parse_json_array(raw):
    s = raw.strip()
    m = re.search(r'```(?:json)?\s*([\s\S]*?)```', s, re.I)
    if m:
        s = m.group(1).strip()
    try:
        obj = json.loads(s)
    except json.JSONDecodeError:
        lo, hi = s.find('['), s.rfind(']')
        if lo == -1 or hi <= lo:
            raise
        obj = json.loads(s[lo:hi+1])
    if isinstance(obj, dict) and isinstance(obj.get('cards'), list):
        obj = obj['cards']
    if not isinstance(obj, list):
        raise ValueError('expected JSON list')
    return obj

def _resolve_block_id(raw_id, allowed):
    if not isinstance(raw_id, str):
        return None
    rid = raw_id.strip()
    if rid in allowed:
        return rid
    if len(rid) >= 8:
        matches = [k for k in allowed if k.startswith(rid)]
        if len(matches) == 1:
            return matches[0]
    return None

def _is_grounded(card, block_texts):
    joined_norm = _norm(' '.join(block_texts))
    excerpt_norm = _norm(card['verbatim_excerpt'])
    val_norm = _norm(card['value_or_claim'])

    # Every number in value_or_claim must exist in the cited source blocks
    val_nums = NUM_RE.findall(val_norm)
    if val_nums:
        block_nums = {_num_norm(n) for n in NUM_RE.findall(joined_norm)}
        if any(_num_norm(n) not in block_nums for n in val_nums):
            return False, 'numeric value not present in cited blocks'

    # Normalized excerpt containment OR >= 60% content-token overlap
    if excerpt_norm and excerpt_norm in joined_norm:
        return True, ''
    ex_toks = [t for t in re.findall(r'[a-z0-9]+', excerpt_norm) if len(t) > 1]
    if not ex_toks:
        return False, 'empty excerpt tokens'
    blk_toks = set(re.findall(r'[a-z0-9]+', joined_norm))
    overlap = sum(1 for t in ex_toks if t in blk_toks) / len(ex_toks)
    if overlap < 0.60:
        return False, f'low excerpt overlap ({overlap:.2f})'
    return True, ''

def validate_map(raw, chunk_obj):
    try:
        cards = _parse_json_array(raw)
    except (ValueError, TypeError, json.JSONDecodeError) as e:
        return {'map_status': 'PARSE_ERROR', 'cards': [], 'dropped': [], 'reason': str(e)}

    allowed = {b['block_id']: b for b in chunk_obj['blocks']}
    valid, dropped = [], []

    for idx, c in enumerate(cards):
        if not isinstance(c, dict):
            dropped.append({'index': idx, 'reason': 'card not dict'})
            continue

        raw_ids = c.get('block_ids')
        if isinstance(raw_ids, str):
            raw_ids = [raw_ids]
        if not isinstance(raw_ids, list) or not raw_ids:
            dropped.append({'index': idx, 'reason': 'missing block_ids'})
            continue

        resolved_ids = []
        bad_id = False
        for rid in raw_ids:
            bid = _resolve_block_id(rid, allowed)
            if bid is None:
                bad_id = True
                break
            if bid not in resolved_ids:
                resolved_ids.append(bid)
        if bad_id or not resolved_ids:
            dropped.append({'index': idx, 'reason': 'unknown block_id'})
            continue

        block_sources = {allowed[i]['source_id'] for i in resolved_ids}
        if len(block_sources) != 1:
            dropped.append({'index': idx, 'reason': 'mixed source_id across block_ids'})
            continue
        true_src = next(iter(block_sources))
        raw_src = _strip_ref(str(c.get('source_id', ''))).strip()
        if raw_src and raw_src != true_src:
            dropped.append({'index': idx, 'reason': f'source_id mismatch ({raw_src} != {true_src})'})
            continue

        clean = {'block_ids': resolved_ids, 'source_id': true_src}
        for k in ('value_or_claim', 'verbatim_excerpt'):
            v = c.get(k)
            s = _strip_ref('' if v is None else str(v))
            clean[k] = s
        if not clean['value_or_claim'] or not clean['verbatim_excerpt']:
            dropped.append({'index': idx, 'reason': 'empty value_or_claim or verbatim_excerpt'})
            continue

        for k in ('target_entity', 'metric_and_role', 'qualifiers_and_boundaries', 'timeframe'):
            v = c.get(k)
            s = _strip_ref('' if v is None else str(v))
            clean[k] = s if s else 'unstated'

        ok, reason = _is_grounded(clean, [allowed[i]['text'] for i in resolved_ids])
        if not ok:
            dropped.append({'index': idx, 'reason': reason})
            continue

        valid.append(clean)

    if cards and not valid:
        return {
            'map_status': 'PARSE_ERROR',
            'cards': [],
            'dropped': dropped,
            'reason': dropped[0]['reason'] if dropped else 'all cards invalid',
        }
    return {'map_status': 'OK', 'cards': valid, 'dropped': dropped}

def assemble(request,plan,map_results):
    """Return a request only when every chunk validates, otherwise original CP.

    Cards and their source text are candidates, not verified entailment. The
    original protected supplemental region remains byte-identical. Unselected
    main blocks are absent in the experimental Reduce context; missed evidence
    remains a material risk and no downstream-performance claim follows.
    """
    if plan.get('status')!='READY_OFFLINE':return {'status':'ORIGINAL_CP','request':request,'reason':plan.get('reason','bypass or unsafe plan')}
    fresh=chunk(request)
    if fresh.get('status')!='READY_OFFLINE' or [x['chunk_id'] for x in fresh['chunks']]!=[x['chunk_id'] for x in plan.get('chunks',[])]:return {'status':'ORIGINAL_CP','request':request,'reason':'stale or unbound chunk plan'}
    plan=fresh
    if len(map_results)!=len(plan['chunks']):return {'status':'ORIGINAL_CP','request':request,'reason':'missing Map output'}
    checked=[];failed=[]
    for result, c in zip(map_results,plan['chunks']):
        if result.get('map_status')=='PARSE_ERROR':failed.append(c);continue
        if result.get('map_status')!='OK':return {'status':'ORIGINAL_CP','request':request,'reason':'unknown Map status'}
        validation=validate_map(json.dumps(result.get('cards'),ensure_ascii=False),c)
        if validation['map_status']!='OK':failed.append(c)
        else:checked.append(validation)
    if not checked:return {'status':'ORIGINAL_CP','request':request,'reason':'all maps failed'}
    unique=[];seen=set()
    for result in checked:
        for card in result['cards']:
            key=json.dumps(card,sort_keys=True,ensure_ascii=False)
            if key not in seen:seen.add(key);unique.append(card)
    if not unique:return {'status':'ORIGINAL_CP','request':request,'reason':'zero cards: do not infer absence of support'}
    selected={i for card in unique for i in card['block_ids']};data=extract(request)
    # Expand only original-order contiguous table runs and their immediate
    # same-source neighbours; never expand an entire source as a side effect.
    blocks=data['blocks']; expanded=set(selected)
    for idx,x in enumerate(blocks):
        if x['block_id'] not in selected:continue
        identity=(x['region'],x['source_id'])
        starts=[j for j in (idx-1,idx,idx+1) if 0<=j<len(blocks) and blocks[j]['table_marked'] and (blocks[j]['region'],blocks[j]['source_id'])==identity]
        for j in starts:
            lo=hi=j
            while lo>0 and blocks[lo-1]['table_marked'] and (blocks[lo-1]['region'],blocks[lo-1]['source_id'])==identity:lo-=1
            while hi+1<len(blocks) and blocks[hi+1]['table_marked'] and (blocks[hi+1]['region'],blocks[hi+1]['source_id'])==identity:hi+=1
            for k in range(lo,hi+1):expanded.add(blocks[k]['block_id'])
            for k in (lo-1,hi+1):
                if 0<=k<len(blocks) and (blocks[k]['region'],blocks[k]['source_id'])==identity and TABLE_NEIGHBOR.search(blocks[k]['text']):expanded.add(blocks[k]['block_id'])
    expanded.update(i for c in failed for i in c['block_ids'])
    main=[x for x in data['blocks'] if x['region']=='main' and x['block_id'] in expanded]
    if not main:return {'status':'ORIGINAL_CP','request':request,'reason':'no selected main grounding block'}
    # Defend against embedded tags in any field before inserting cards into the
    # source-tagged user context consumed by downstream grounding utilities.
    if any('[ref_id=' in str(v) for card in unique for v in card.values()):return {'status':'ORIGINAL_CP','request':request,'reason':'embedded source tag in cards'}
    a,b,c=data['segments'];m=request['messages'][1]['content'];table='\nEvidence cards (unverified; inspect source blocks):\n'+json.dumps(unique,ensure_ascii=False)+'\nVerbatim grounding blocks:\n'
    new=m[:a]+table+''.join(x['text'] for x in main)+m[b:];out=copy.deepcopy(request);out['messages'][1]['content']=new;out['messages'][0]['content']+='\n\n'+REDUCE_INSTRUCTION
    try:
        _parse_main(new)
        if not new.endswith(m[b:]):raise ValueError('supplement changed')
    except Exception as e:return {'status':'ORIGINAL_CP','request':request,'reason':'reduce parse failure: '+str(e)}
    return {'status':'READY_FOR_REDUCE','request':out,'cards':unique,'selected_block_ids':sorted(selected),'included_block_ids':sorted({x['block_id'] for x in main} | {x['block_id'] for x in data['blocks'] if x['region']=='supplemental'}),'protected_supplement_preserved':True,'failed_chunk_ids':[c['chunk_id'] for c in failed]}

# V2-F is the filtered assembler; V2-A retains the complete original context.
assemble_filtered = assemble

def assemble_augmented(request, plan, map_results, max_wire_bytes=256000, max_registry_bytes=16000):
    """Add authenticated but semantically unverified cards without filtering CP."""
    filtered=assemble_filtered(request,plan,map_results)
    if filtered.get('status')!='READY_FOR_REDUCE':
        return {'status':'ORIGINAL_CP','request':request,'reason':filtered.get('reason','unsafe cards')}
    cards=filtered['cards']
    registry='\nEvidence registry (unverified navigation aid; original evidence follows):\n'+json.dumps(cards,ensure_ascii=False)+'\n'
    if len(registry.encode())>max_registry_bytes:return {'status':'ORIGINAL_CP','request':request,'reason':'registry exceeds bounded size'}
    data=extract(request);a,b,c=data['segments'];original=request['messages'][1]['content'];out=copy.deepcopy(request)
    out['messages'][1]['content']=original[:a]+registry+original[a:]
    out['messages'][0]['content']+='\n\n'+REDUCE_INSTRUCTION
    if len(json.dumps(out,ensure_ascii=False).encode())>max_wire_bytes:return {'status':'ORIGINAL_CP','request':request,'reason':'augmented serialized request exceeds bound'}
    try:
        _parse_main(out['messages'][1]['content'])
        if out['messages'][1]['content']!=original[:a]+registry+original[a:]:raise ValueError('original evidence changed')
    except Exception as ex:return {'status':'ORIGINAL_CP','request':request,'reason':'augmentation integrity: '+str(ex)}
    return {'status':'READY_FOR_REDUCE_AUGMENTED','request':out,'cards':cards,'failed_chunk_ids':filtered['failed_chunk_ids'],'original_context_preserved':True}
