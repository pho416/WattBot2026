import json,glob,sys,collections
sys.path.insert(0,'.')
from wattbot.common import digest
from repro.cp_runtime.mock_pipeline import PROVIDER
R='outputs/research/'; D=R+'canonical_candidate_v2_post_eval_diagnosis_20261201/'
lin={x['qid']:x for x in json.load(open(R+'authoritative_pipeline_lineage_20261201/REQUEST_LINEAGE_59Q.json'))['rows']}
rows=[]
for q in sorted(lin):
    f=D+f'replay59/build_{q}/checkpoint_validate_dry_run.jsonl'
    try: rec=json.loads(open(f).read().splitlines()[0])
    except Exception as e: rows.append({'qid':q,'build':'FAILED','err':open(D+f'replay59/build_{q}.out').read()[-200:]}); continue
    fr=rec['final_request']; rc=rec['receipt']; h=lin[q]
    rows.append({'qid':q,'cp_match':rc['final_request_sha256']==h['cp_unpinned_sha256'],'pinned_match':digest({**fr,'provider':PROVIDER})==h['pinned_canonical_sha256'],'hist_branch':h['base_branch'],'hist_repair':h['p_repair_source'],'fresh_repair':(rc.get('prv_planner') or {}).get('source'),
      'rafr_hist':h['p_rafr_status'],'rafr_now':(rc.get('rafr_visual') or {}).get('status'),'recov_hist':h['recovered_node_ids'],'recov_now':(rc.get('cp') or {}).get('recovery',{}).get('selected_node_ids'),'node_ids_recorded_hist':h['node_ids_recorded_on_b5_fixture'],'v1_hist':h['visual_v1_record_present'],'v1_now':(rc.get('cp') or {}).get('visual_present'),'base_hist':h['base_request_sha256'][:10],'wire':rc['final_wire_bytes']})
ok=[r for r in rows if r.get('cp_match')]; bad=[r for r in rows if r.get('build')!='FAILED' and not r['cp_match']]
print('builds',len(rows),'failed',sum(r.get('build')=='FAILED' for r in rows),'| CP request match',len(ok),'| pinned canonical match',sum(r.get('pinned_match',False) for r in rows),'| mismatches',len(bad))
for r in bad:
    why=[]
    if sorted(r['recov_hist'] or [])!=sorted(r['recov_now'] or []): why.append(f"recovery hist={r['recov_hist']} now={r['recov_now']} (hist node ids recorded={r['node_ids_recorded_hist']})")
    if (r['rafr_hist'] or 'none')!=(r['rafr_now'] or 'none') and (r['rafr_hist'],r['rafr_now'])!=(None,'fallback'): why.append(f"rafr hist={r['rafr_hist']} now={r['rafr_now']}")
    if bool(r['v1_hist'])!=bool(r['v1_now']): why.append(f"v1 hist={r['v1_hist']} now={r['v1_now']}")
    r['why']=why; print(r['qid'],r['hist_branch'],r['hist_repair'],'->',r['fresh_repair'],'|',why)
json.dump({'rows':rows,'cp_match':len(ok),'mismatch_qids':[r['qid'] for r in bad]},open(D+'REPLAY_59_RESULTS.json','w'),indent=1,default=str)
