import json,gzip,hashlib,collections
from pathlib import Path
O=Path('outputs/research/component_position_localization_20261128'); inv=json.load(open('outputs/research/context_position_ablation_20261128/WIRE_BLOCK_INVENTORY.json'));a=json.load(open('outputs/research/local_context_ablation_20261128/LOCAL_CLAIM_AND_BLOCK_AUDIT.json'));r=list(map(json.loads,gzip.open('outputs/research/local_context_ablation_20261128/POSITION_ONLY_CANDIDATES.jsonl.gz','rt')));base={x['question_id']:x['request']['messages'][1]['content'] for x in map(json.loads,gzip.open('outputs/research/cp_full60_stability_prep_20261128/FROZEN_60_PINNED_REQUESTS.jsonl.gz','rt')) if x['question_id'] in a};report={}
for row in r:
 q=row['question_id'];blocks=inv[q]['blocks'];s=base[q]; mapping={int(k):v for k,v in row['destination_to_original_ordinal'].items()};n=row['request']['messages'][1]['content'];new_offsets={};end=0
 for b in blocks:
  dest=b['ordinal'];src=mapping[dest];start_new=end+b['start']-(blocks[dest-1]['end'] if dest else 0);new_offsets[src]=start_new;end=start_new+blocks[src]['end']-blocks[src]['start'];assert n[start_new:end]==s[blocks[src]['start']:blocks[src]['end']]
 mov=[]
 for b in blocks:
  src=b['ordinal']; dst=next(k for k,v in mapping.items() if v==src);neighbor=lambda j: blocks[mapping[j]]['source_id'] if 0<=j<len(blocks) and blocks[mapping[j]]['placement']==b['placement'] else None
  mov.append({'source':b['source_id'],'sha256':b['text_sha256'],'old_ordinal':src,'new_ordinal':dst,'old_offset':b['start'],'new_offset':new_offsets[src],'placement':b['placement'],'old_neighbors':[blocks[src-1]['source_id'] if src and blocks[src-1]['placement']==b['placement'] else None,blocks[src+1]['source_id'] if src+1<len(blocks) and blocks[src+1]['placement']==b['placement'] else None],'new_neighbors':[neighbor(dst-1),neighbor(dst+1)],'recovery_origin':b['origin']})
 groups={k:[next(t for t in mov if t['old_ordinal']==i) for i in ids] for k,ids in a[q]['reviewed_claim_groups'].items()};report[q]={'block_count':len(blocks),'original_request_sha':row['original_canonical_sha256'],'permuted_request_sha':row['canonical_sha256'],'reviewed_groups':groups,'all_block_movements':mov}
(O/'BLOCK_MOVEMENT_TRACE.json').write_text(json.dumps(report,indent=2)+'\n')
for q,d in report.items():
 print('\n',q)
 for k,v in d['reviewed_groups'].items():print(k,[(x['old_ordinal'],x['new_ordinal'],x['source'],x['old_offset'],x['new_offset']) for x in v])
