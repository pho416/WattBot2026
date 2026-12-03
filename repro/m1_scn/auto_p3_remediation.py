"""Pre-dispatch P3 remediation; no gold, no network, no runtime promotion."""
from __future__ import annotations
import gzip,hashlib,json,re,sys
from functools import lru_cache
from pathlib import Path
from decimal import Decimal
from typing import Any
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
from repro.m1_scn.evaluate_phase_b2 import _split_ref_blocks,verify_excerpt_in_doc,verify_decimal_calculation
from repro.m1_scn.prepare_phase_d import PHASE_D_SYSTEM_PROMPT
from wattbot.common import digest
P=ROOT/'outputs/research/cp_full60_stability_prep_20261128'
COHORT=('q009','q029','q004','q086')
PROVIDER={'only':['wafer/us'],'allow_fallbacks':False,'max_price':{'prompt':0.036,'completion':0.5,'request':0}}

def signature(c:dict)->str:
    """All semantically relevant supplied fields are identity-bearing; no cross-path merge."""
    keys=('input_operands','derived_operands','mathematical_expression','assumptions','scope_compatibility_notes','answer_unit','interpretation_label')
    return json.dumps({k:c.get(k) for k in keys},sort_keys=True,ensure_ascii=False,separators=(',',':'))

def value_in_excerpt(value:Any,excerpt:str)->bool:
    if value is None or not excerpt:return False
    v=str(value).strip().replace(',','')
    norm=excerpt.replace(',','')
    if v and re.search(r'(?<![\d.])'+re.escape(v)+r'(?![\d.])',norm,re.I): return True
    try: wanted=Decimal(v)
    except Exception: return False
    for number,scale in re.findall(r'(?<![\d.])([\d]+(?:\.[\d]+)?)\s+(million|billion|thousand)\b',norm,re.I):
        if Decimal(number)*{'thousand':Decimal(1000),'million':Decimal(1000000),'billion':Decimal(1000000000)}[scale.lower()]==wanted:return True
    return False

@lru_cache(maxsize=64)
def source_pdf(sid):
    # Independently authenticate the source asset to the existing parse manifest,
    # then compare quotes with text extracted from that very asset.
    import fitz
    manifest={x['doc_id']:x for x in json.loads((ROOT/'data/processed/parse_manifest.json').read_text())['documents']}
    path=ROOT/'data/papers'/(sid+'.pdf')
    if not path.is_file() or sid not in manifest:return False,''
    matched=hashlib.sha256(path.read_bytes()).hexdigest()==manifest[sid].get('source_sha256')
    with fitz.open(path) as doc:text='\n'.join(page.get_text() for page in doc)
    return matched,text

def evidence_states(sid,excerpt,docs):
    visible=verify_excerpt_in_doc(sid,excerpt,docs)
    authenticated,text=source_pdf(sid)
    pdf_quote=verify_excerpt_in_doc(sid,excerpt,{sid:text})['pdf_norm_match'] if authenticated else False
    return {'source_visible':visible['source_id_visible'], 'context_quote_match':visible['pdf_norm_match'],
            'source_file_digest_matches_manifest':authenticated, 'original_pdf_quote_match':pdf_quote,
            'passage_authenticated':authenticated and visible['pdf_norm_match'] and pdf_quote}


def unit_state(expected, actual):
    """Only known, disjoint dimensional types are contradictions; others are unknown."""
    def family(v):
        v=str(v or '').strip().lower()
        if v in ('times','time','multiplier','ratio','fold'):return 'ratio'
        if re.fullmatch(r'(?:u\.s\. )?household-years?',v):return 'household-year'
        if v in ('kwh','mwh','gwh','wh'):return 'energy'
        if v in ('years','year','days','day','hours','hour'):return 'time'
        if v in ('liters','litres','liter','litre'):return 'volume'
        return None
    a,b=family(expected),family(actual)
    if a is None or b is None:return 'unknown'
    return 'verified' if a==b else 'contradicted'

def build_options(qid:str,b2:dict,stab:dict,request:dict)->dict:
    user=request['messages'][1]['content'];docs=_split_ref_blocks(user);e5=stab['ensemble'];opts=[]
    expected_unit=json.loads(re.search(r'Additional info \(JSON\): (\{[^\n]+\})',user).group(1))['answer_unit']
    # E5 is always a separate, symmetric-schema path: equivalence cannot be
    # established when its original answer lacks structured operand bindings.
    e5opt={'origin':'native_e5','type':'baseline','operands':[],'expression':None,'assumptions':[],
           'quantity':None,'semantic_support':'not_independently_verified',
           'mapping':{'action':'preserve_e5','candidate_id':'E5','answer_value':e5['answer'],'refs':e5['refs'],'replacement_eligible':False,'reason':'baseline'}}
    candidates=[]
    for c in b2.get('candidate_calculations') or []:
        operands=[]
        for op in c.get('input_operands') or []:
            sid=str(op.get('source_id') or '');excerpt=str(op.get('excerpt') or '');v=evidence_states(sid,excerpt,docs)
            operands.append({'name':op.get('name'),'value':op.get('value'),'unit':op.get('unit'),'quantity':op.get('name'),'scope':op.get('scope'),'qualifier':op.get('qualifier'),'source_id':sid,'excerpt':excerpt,**v,'value_in_excerpt':value_in_excerpt(op.get('value'),excerpt)})
        citations=sorted({str(o.get('source_id')) for o in operands if o.get('source_id')})
        fully=bool(operands) and all(o['passage_authenticated'] and o['value_in_excerpt'] for o in operands)
        arithmetic=verify_decimal_calculation(c.get('mathematical_expression'),c.get('computed_result'))
        derived=[verify_decimal_calculation(x.get('expression'),x.get('value')) for x in (c.get('derived_operands') or [])]
        arithmetic_state='contradicted' if arithmetic['incorrect_arithmetic'] or any(x['incorrect_arithmetic'] for x in derived) else 'verified' if arithmetic['arith_ok'] and all(x['arith_ok'] for x in derived) else 'unknown'
        units=unit_state(expected_unit,c.get('answer_unit'))
        eligible=fully and arithmetic_state!='contradicted' and units!='contradicted'
        reason='semantic_resolution_pending' if eligible else 'invalid_arithmetic' if arithmetic_state=='contradicted' else 'incompatible_units' if units=='contradicted' else 'unverified_or_unbound_operand'
        candidates.append({'origin':'b2_candidate','type':'quantitative','operands':operands,
            'expression':c.get('mathematical_expression'),'derived_operands':c.get('derived_operands') or [],
            'assumptions':c.get('assumptions') or [],'quantity':c.get('interpretation_label'),
            'scope_compatibility_notes':c.get('scope_compatibility_notes'),'semantic_support':'unknown','arithmetic_state':arithmetic_state,'unit_compatibility':units,'explicit_contradiction':False,
            'identity_signature':signature(c),'mapping':{'action':'candidate_only','candidate_id':c.get('id'),
            'answer_value':c.get('computed_result'),'refs':citations,'replacement_eligible':eligible,'reason':reason}})
    for c in b2.get('qualitative_candidates') or []:
        ops=[]
        for e in c.get('supporting_evidence') or []:
            sid=str(e.get('source_id') or '');v=evidence_states(sid,e.get('excerpt'),docs)
            ops.append({'name':None,'value':None,'unit':None,'quantity':None,'scope':e.get('scope'),'qualifier':e.get('qualifier'),'source_id':sid,'excerpt':e.get('excerpt'),**v,'value_in_excerpt':None})
        candidates.append({'origin':'b2_candidate','type':'qualitative','operands':ops,'expression':None,
            'assumptions':c.get('assumptions') or [],'quantity':c.get('reasoning_basis'),'semantic_support':'not_independently_verified',
            'arithmetic_state':'unknown','unit_compatibility':'unknown','explicit_contradiction':False,'identity_signature':json.dumps(c,sort_keys=True,ensure_ascii=False),'mapping':{'action':'candidate_only',
            'candidate_id':c.get('id'),'answer_value':c.get('claim_value'),'refs':sorted({o['source_id'] for o in ops if o['source_id']}),
            'replacement_eligible':bool(ops) and all(o['passage_authenticated'] for o in ops),'reason':'semantic_resolution_pending' if ops and all(o['passage_authenticated'] for o in ops) else 'unverified_operand'}})
    # Never merge paths merely because signatures/source IDs match. Exact
    # candidate IDs stay separate; semantic equality is not inferred.
    opts=[e5opt]+sorted(candidates,key=lambda x:(x['type'],x['identity_signature'],str(x['mapping']['candidate_id'])))
    for i,o in enumerate(opts):o['option_id']='opt_'+chr(ord('A')+i)
    return {'question_id':qid,'options':opts,'source_visibility_only_not_entailment':True,'gold_used':False}

def prompt_option(o:dict)->dict:
    out={k:o[k] for k in ('option_id','origin','type','operands','expression','assumptions','quantity','semantic_support')}
    # Keep operand values but remove a trailing computed result; this is a
    # methodology comparison, not presentation of candidate final answers.
    if isinstance(out['expression'],str):
        out['expression']=re.sub(r'\s*=\s*[-+]?\d[\d,.]*\s*$','',out['expression']).strip()
    return out

def prepare():
    b2={x['question_id']:json.loads(x['raw_content']) for x in map(json.loads,(P/'PHASE_B2_RESPONSES.jsonl').read_text().splitlines())}; st={x['question_id']:x for x in json.loads((P/'STABILITY_59_F1_RESULTS.json').read_text())['questions']};cp={x['question_id']:x['request'] for x in map(json.loads,gzip.open(P/'FROZEN_60_PINNED_REQUESTS.jsonl.gz','rt')) if x['question_id'] in COHORT}
    sets={q:build_options(q,b2[q],st[q],cp[q]) for q in COHORT}; rows=[]
    for q in COHORT:
        b=cp[q];user=b['messages'][1]['content'];question=re.search(r'\nQuestion: (.*?)\n\nContext:',user,re.S).group(1);unit=json.loads(re.search(r'Additional info \(JSON\): (\{[^\n]+\})',user).group(1))['answer_unit']
        for ordering in ('forward','reverse'):
            opts=[prompt_option(o) for o in sets[q]['options']];opts=opts if ordering=='forward' else list(reversed(opts))
            msg=f'Question: {question}\nAnswer_unit: {unit}\n\nCompeting methodological paths (do not calculate a final answer):\n'+json.dumps(opts,ensure_ascii=False,indent=2)+'\n\n'+user+'\n\nResolution JSON:'
            obj={'model':b['model'],'messages':[{'role':'system','content':PHASE_D_SYSTEM_PROMPT},{'role':'user','content':msg}],'temperature':0.0,'max_tokens':16384,'reasoning':{'effort':'medium'},'provider':PROVIDER};wire=json.dumps(obj,ensure_ascii=False).encode();
            if len(wire)>256000:raise ValueError('request over wire guard')
            assert user in msg
            rows.append({'question_id':q,'ordering':ordering,'option_ids':[o['option_id'] for o in opts],'canonical_sha256':digest(obj),'wire_sha256':hashlib.sha256(wire).hexdigest(),'wire_bytes':len(wire),'request':obj})
    (P/'AUTO_P3_REMEDIATED_OPTION_MAPPING.json').write_text(json.dumps({'status':'FROZEN_GOLD_INDEPENDENT_CONDITIONAL_MAPPING','cases':sets},indent=2,ensure_ascii=False)+'\n')
    arc=P/'AUTO_P3_REMEDIATED_8_REQUESTS.jsonl.gz'
    with gzip.open(arc,'wt',encoding='utf8') as f:
        for r in rows:f.write(json.dumps(r,ensure_ascii=False)+'\n')
    return sets,rows
if __name__=='__main__':
    a,b=prepare();print('prepared',len(a),'cases',len(b),'requests; paid calls 0')
