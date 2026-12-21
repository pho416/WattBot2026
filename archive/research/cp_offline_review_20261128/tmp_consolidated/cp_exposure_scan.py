import re,json,hashlib
from pathlib import Path
root=Path('outputs/research');a=json.load(open(root/'stage18_preflight/stage18_0_20261127/STAGE18_HOLDOUT_ACCOUNTING.json'));strict=set(a['strictest_all_time_repository_audit_of_41_remaining']['strict_zero_touch_remaining_ids']);old=set(a['strictest_all_time_repository_audit_of_41_remaining']['pre_stage13_touched_ids']);rest=set(a['stage17_exposure_definition_reproduction']['post_gate3_remaining_ids']);paths=[]
for p in root.rglob('*'):
 if not p.is_file() or p.suffix.lower() not in ('.json','.jsonl') or not any(w in p.name.lower() for w in ('manifest','exposure','cohort')):continue
 if any(w in str(p).lower() for w in ('holdout','zero_touch','stage18_preflight')):continue
 paths.append(p)
pat1=re.compile(rb'"(?:question_id|qid)"\s*:\s*"(q\d{3,})"',re.I);pat2=re.compile(rb'"(?:question_ids|qids|cohort_ids)"\s*:\s*\[([^\]]{0,10000})\]',re.I|re.S);idpat=re.compile(rb'"(q\d{3,})"')
hits=[];allids=set()
for p in paths:
 try:b=p.read_bytes()
 except OSError:continue
 found={x.decode() for x in pat1.findall(b)}
 for chunk in pat2.findall(b):found.update(x.decode() for x in idpat.findall(chunk))
 allids.update(found);h=found&strict
 if h:hits.append({'path':str(p),'reserved_identifier_count':len(h)})
print('manifest files scanned',len(paths),'unique referenced qids',len(allids),'strict-id-referencing manifests',len(hits),'touched-old-id count',len(allids&old),'prior-unexposed-ref count',len(allids&rest));
for h in hits[:30]:print(h)
Path('/tmp/cp_exposure_meta.json').write_text(json.dumps({'manifest_count':len(paths),'unique_referenced_ids_count':len(allids),'strict_id_reference_files':hits,'previously_touched_26_seen_again_count':len(allids&old),'post_gate3_ids_referenced_count':len(allids&rest)},indent=2))
