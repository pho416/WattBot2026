import gzip,json,re
from pathlib import Path
from repro.post_oracle.evidence_prioritization import apply_evidence_prioritization,_BLOCK_RE
O=Path('outputs/research/component_position_localization_20261128');out={}
for r in map(json.loads,gzip.open('outputs/research/cp_full60_stability_prep_20261128/FROZEN_60_PINNED_REQUESTS.jsonl.gz','rt')):
 q=r['question_id']
 if q not in ('q029','q052','q183','q004'):continue
 b=r['request'];s=b['messages'][1]['content'];qt=re.search(r'\nQuestion: (.*?)\n\nContext:',s,re.S).group(1);unit=json.loads(re.search(r'Additional info \(JSON\): (\{[^\n]+\})',s).group(1))['answer_unit'];x,receipt=apply_evidence_prioritization(b,question=qt,answer_unit=unit);n=x['messages'][1]['content'];pre=lambda m:m[:m.index('Return STRICT JSON')].count('[ref_id=');after=lambda m:m[m.index('Return STRICT JSON'):m.index('JSON Answer:')].count('[ref_id=');regex=list(_BLOCK_RE.finditer(s));out[q]={'original_blocks_before_contract':pre(s),'candidate_blocks_before_contract':pre(n),'original_supplemental':after(s),'candidate_supplemental':after(n),'regex_block_contains_contract':sum('Return STRICT JSON' in m.group() for m in regex),'receipt':receipt,'limitation':'read-only offline diagnostic of held S; receipt block preservation does not demonstrate placement boundary preservation'}
(O/'HELD_S_READ_ONLY_INTEGRITY.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out,indent=2))
