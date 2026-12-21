"""Gold-independent decision freezing, followed by separate official scoring."""
import hashlib,io,json,contextlib,math
from pathlib import Path

def decide(options,forward,reverse):
    """Return E5 on any unresolved, unverified, order-dependent or invalid decision."""
    try:
        fs=[forward,reverse]
        if any(x.get('finish_reason')!='stop' or not isinstance(x.get('parsed'),dict) for x in fs):raise ValueError('invalid_or_truncated')
        p=[x['parsed'] for x in fs]
        if any(x.get('preservation_recommendation')!='resolve_to_option' or not math.isfinite(float(x.get('confidence',0))) or float(x.get('confidence',0))<.75 for x in p):raise ValueError('insufficient_confidence_or_preserve')
        ids=[x.get('resolved_option_id') for x in p]
        if not ids[0] or ids[0]!=ids[1]:raise ValueError('ordering_disagreement')
        o=next(o for o in options if o['option_id']==ids[0]);mapping=o['mapping']
        if not mapping.get('replacement_eligible'):raise ValueError('replacement_ineligible')
        if any(not op.get('passage_authenticated') for op in o['operands']):raise ValueError('unverified_operand')
        if o.get('arithmetic_state')=='contradicted' or o.get('unit_compatibility')=='contradicted' or o.get('explicit_contradiction'):raise ValueError('explicit_contradiction')
        # P3, not a pre-existing semantic verifier, resolves unknown relevance.
        # Both orders must positively ground their classification in supplied source IDs.
        for result in p:
            classifications=result.get('option_classifications',{})
            if [k for k,v in classifications.items() if isinstance(v,dict) and v.get('condition')=='required'] != [ids[0]]:raise ValueError('material_ambiguity')
            classification=classifications.get(ids[0],{})
            refs=classification.get('evidence_refs') or []
            if classification.get('condition')!='required' or not str(classification.get('rationale') or '').strip():raise ValueError('no_positive_support')
            if not refs or not set(refs).issubset(set(mapping['refs'])):raise ValueError('unavailable_source_support')
        return {'action':'apply_b2_candidate','option_id':ids[0],'candidate_id':mapping['candidate_id'],'answer_value':mapping['answer_value'],'refs':mapping['refs']}
    except (ValueError,TypeError,KeyError,StopIteration,AttributeError):
        baseline=next((o.get('mapping',{}) for o in options if o.get('mapping',{}).get('candidate_id')=='E5'),{})
        return {'action':'preserve_e5','candidate_id':'E5','answer_value':baseline.get('answer_value'),'refs':baseline.get('refs')}

def freeze_decisions(path,decisions):
    p=Path(path)
    if p.exists():raise FileExistsError('refusing to overwrite frozen decisions')
    data=(json.dumps(decisions,sort_keys=True,ensure_ascii=False,indent=2)+'\n').encode();p.write_bytes(data)
    return hashlib.sha256(data).hexdigest()

def evaluate_frozen_decisions(path,expected_sha,gold_path):
    """Only now load gold; Score.score supplies the original official F1 metric."""
    p=Path(path);raw=p.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=expected_sha:raise ValueError('decisions not frozen or hash mismatch')
    decisions=json.loads(raw)
    gold=json.loads(Path(gold_path).read_text())
    import pandas as pd
    import Score
    records=[]
    for d in decisions:
        q=d['question_id'];g=gold[q];a=d['answer_value'];refs=d['refs'];ref=repr(refs) if isinstance(refs,list) and refs else 'is_blank' if not refs else str(refs)
        sol=pd.DataFrame([g]);sub=pd.DataFrame([{'id':q,'answer_value':str(a),'answer_unit':g['answer_unit'],'ref_id':ref,'explanation':'frozen decision'}])
        with contextlib.redirect_stdout(io.StringIO()):score=Score.score(sol,sub,'id')
        records.append({'question_id':q,'score':score})
    return records
