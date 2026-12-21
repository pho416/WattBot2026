import json,hashlib
from pathlib import Path
P=Path('outputs/research/cp_transfer_audit_20261129');O=Path('outputs/research/qwen_original_runtime_restoration_20261130')
files=['WP2_FULL_CONTEXT_SCORES.jsonl','VAL6_SCORES_REUSED.jsonl','VAL6_SCORES_p1.jsonl','VAL6_SCORES_p2.jsonl']; rows=[json.loads(l) for f in files for l in open(P/f)]; cases={}
for z in rows:
 if z.get('status')=='ok':cases[(z['qid'],z['ordinal'])]=z
# Only authenticated complete original contexts. Stable deterministic selection, before restored outputs.
chosen={}
def add(k,why):
 if k not in chosen:chosen[k]={'qid':k[0],'ordinal':k[1],'why':[],'historical_score':cases[k]['score'],'evidence_sha256':cases[k]['evidence_sha256'],'historical_input_tokens':cases[k]['input_tokens']}
 chosen[k]['why'].append(why)
for q in ['q029','q004','q025']:
 z=[(k,v) for k,v in cases.items() if k[0]==q]
 for key,why in [(lambda t:(t[1]['score'],t[0][1]),'lowest score'),(lambda t:(-t[1]['score'],t[0][1]),'highest score'),(lambda t:(abs(t[1]['score']),t[0][1]),'closest to zero'),(lambda t:(-t[1]['input_tokens'],t[0][1]),'longest tokenized input'),(lambda t:(t[1]['input_tokens'],t[0][1]),'shortest tokenized input')]:add(min(z,key=key)[0],why)
# Existing preidentified structured table, irrespective of its outcome.
add(('q029',98),'authenticated table occurrence from previous original CP inventory')
out={'selection_rule':'preselected per q029/q004/q025 min score, max score, nearest zero, longest and shortest cached input; ties earliest original ordinal; plus previously authenticated q029 table occurrence 98; deduplicated','reference':sorted(chosen.values(),key=lambda x:(x['qid'],x['ordinal'])),'historical_token_ids_or_masks':'not retained in saved score artifacts: input count and evidence SHA only; token-ID equality to historical cannot be proven from these receipts','frozen_operator':'original positive >0; descending score among positives, stable original-order tie-break','no_restored_scores_inspected':True}
(O/'FROZEN_REFERENCE.json').write_text(json.dumps(out,indent=2)+'\n');print('references',len(out['reference']));print(hashlib.sha256((O/'FROZEN_REFERENCE.json').read_bytes()).hexdigest())
