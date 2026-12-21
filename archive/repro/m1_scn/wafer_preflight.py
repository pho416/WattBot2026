"""Offline refreeze and conservative preflight; never sends inference requests."""
import copy, gzip, hashlib, json
from decimal import Decimal as D
from pathlib import Path
from repro.m1_scn.prompt_variants import apply_variant

OUT = Path('outputs/research/m1_scn_prompt_screen_20261128')
ROUTE = {'only':['wafer/us'], 'allow_fallbacks':False, 'max_price':{'prompt':0.036,'completion':0.50,'request':0}}
ARMS = ('A','M1_S','M1_C','M1_N')
def canonical(x): return hashlib.sha256(json.dumps(x,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
def pin(x):
    x = copy.deepcopy(x); x['provider'] = copy.deepcopy(ROUTE); return x

def main():
    manifest=json.loads((OUT/'M1_SCN_SCREENING_MANIFEST.json').read_text())
    token=json.loads((OUT/'M1_SCN_TOKEN_AUDIT.json').read_text())
    gates=json.loads((OUT/'M1_SCN_BUDGET_AND_ACCEPTANCE_GATES.json').read_text())
    endpoint=json.loads((OUT/'M1_SCN_WAFER_ENDPOINT_SNAPSHOT.json').read_text())['data']
    e=next(x for x in endpoint['endpoints'] if x['tag']=='wafer/us')
    assert endpoint['id']=='deepseek/deepseek-v4.1-flash-1017' and e['context_length']==1048576
    assert D(e['pricing']['prompt'])<=D('0.000000036') and D(e['pricing']['completion'])<=D('0.0000005')
    assert e['max_completion_tokens']>=8192 and e['status']==0
    with gzip.open(OUT/'M1_SCN_SCREENING_REQUESTS.jsonl.gz','rt') as f: old=[json.loads(x) for x in f]
    assert len(old)==72 and 'q057' not in manifest['cohort']
    audit={(x['question_id'],x['arm']):x for x in token['measurements']}
    originals={(x['question_id'],x['arm']):x for x in old}
    assert len(originals)==72 and set(originals)=={(q,a) for q in manifest['cohort'] for a in ARMS}
    entries=[]; estimated=D(0); peak=D(0); conditional_peak=D(0); conditional_total=D(0)
    reserve=D(1048576)*D('0.000000036')+D(8192)*D('0.0000005')
    for r in old:
        q,a=r['question_id'],r['arm']; body=r['request']
        assert canonical(body)==r['request_sha256']
        assert body==apply_variant(originals[q,'A']['request'],a)
        assert body['max_tokens']==8192 and body['model']==endpoint['id']
        pinned=pin(body); assert pinned==apply_variant(pin(originals[q,'A']['request']),a)
        before=copy.deepcopy(pinned);before['provider']=body['provider'];assert before==body
        wire=json.dumps(pinned,ensure_ascii=False).encode();assert len(wire)<=256000
        t=audit[q,a];assert t['canonical_sha256']==r['request_sha256']
        assert t['public_template_total_tokens']<e['context_length']
        estimate=D(t['public_template_input_tokens'])*D('0.000000036')+D(450)*D('0.0000005')
        cond=D(len(wire)+2048)*D('0.000000036')+D(8192)*D('0.0000005')
        peak=max(peak,estimated+reserve);conditional_peak=max(conditional_peak,estimated+cond);conditional_total+=cond
        entries.append({'question_id':q,'arm':a,'original_sha256':r['request_sha256'],'canonical_sha256':canonical(pinned),'wire_sha256':hashlib.sha256(wire).hexdigest(),'wire_bytes':len(wire),'public_template_input_tokens':t['public_template_input_tokens'],'estimated_cost_usd':str(estimate),'context_ceiling_reservation_usd':str(reserve),'request':pinned})
        estimated+=estimate
    assert len({x['canonical_sha256'] for x in entries})==72
    budget={'status':'STOP_BEFORE_DISPATCH','reason':'Budget and provider-side token accounting cannot be guaranteed for all 72 under the authorized cap.','experiment_hard_cap_usd':'0.12','new_paid_calls':0,'prior_q057_reservation_untouched_usd':'0.008842312','expected_cost_450_output_tokens_usd':str(estimated),'context_ceiling_single_reservation_usd':str(reserve),'context_ceiling_projected_sequential_peak_usd':str(peak),'context_ceiling_total_reservations_usd':str(reserve*72),'output_only_72_request_max_usd':str(D(72)*D(8192)*D('0.0000005')),'conditional_bytes_plus_2048_sequential_peak_usd':str(conditional_peak),'conditional_bytes_plus_2048_total_reservations_usd':str(conditional_total),'conditional_bound_warning':'Bytes plus 2048 is not a verified provider framing bound.','peak_definition':'maximum prior estimated settled spend plus the next reservation in frozen order; estimated settlements are not a worst-case guarantee','context_reservation_definition':'Full advertised context as input plus max completion, deliberately double counting shared context; excludes any unverified provider-specific fees.','provider_template':'Public model template measured; actual provider template/hidden framing not verified.','pricing_endpoint':'https://openrouter.ai/api/v1/models/deepseek/deepseek-v4.1-flash-1017/endpoints','routing':ROUTE,'acceptance_gates_unchanged':gates['passing_gates']}
    with gzip.open(OUT/'M1_SCN_WAFER_REQUESTS.jsonl.gz','wt') as f:
        for r in entries:f.write(json.dumps(r,ensure_ascii=False)+'\n')
    m={'status':'FROZEN_BLOCKED_NO_DISPATCH','baseline':'fresh routing-pinned CP A; not exact historical request','cohort':manifest['cohort'],'count':len(entries),'per_arm':{a:18 for a in ARMS},'requests':[{k:v for k,v in r.items() if k!='request'} for r in entries]}
    (OUT/'M1_SCN_WAFER_MANIFEST.json').write_text(json.dumps(m,indent=2,ensure_ascii=False)+'\n')
    (OUT/'M1_SCN_WAFER_BUDGET.json').write_text(json.dumps(budget,indent=2)+'\n')
    (OUT/'M1_SCN_WAFER_PREFLIGHT_REPORT.md').write_text('# Wafer screening preflight\n\nSTOP: no paid calls. The $0.12 budget cannot guarantee completion. The 72 allowed maximum outputs alone cost $0.294912 at the verified ceiling, before input. The provider-side template is not established, so the bytes-plus-2048 planning envelope is conditional, not a guaranteed token bound. Even using expected prior settlements and the provider context ceiling for the next reservation, the projected peak is $'+str(peak)+'.\n\nAll 72 refrozen bodies differ from the originals only in routing, with exact treatment insertion verified against the shared fresh pinned A. The old q057 reservation remains untouched. Public-template measurements fit the advertised context but do not prove actual provider tokenization or framing. See the manifest and budget JSON for identities and calculations. No evidence was altered.\n')
    print(json.dumps(budget,indent=2))
if __name__=='__main__':main()
