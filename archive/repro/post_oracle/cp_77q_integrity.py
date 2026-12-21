"""Offline paired 77q retrieval and serialized-evidence integrity; no model calls."""
import csv,json,re,sqlite3,sys
from pathlib import Path
from types import SimpleNamespace
ROOT=Path(__file__).resolve().parents[3];sys.path.insert(0,str(ROOT))
from wattbot.retrieval import lexical_ranking as lr
from wattbot.retrieval.packing.base import RankTracker
from wattbot.retrieval.packing.packer import fusion_preserving_select_and_pack_v2
from wattbot.retrieval.packing.controlled_eval import _extract_c2_terms
from wattbot.retrieval.lexical.controls import TREATMENTS, aggregate_cross_query_rrf, classify_node_kind, run_per_query_retrieval
from wattbot.retrieval.lexical.replay import _group_recall, _load_77q_cohort
from wattbot.retrieval.expansion.protected import apply_protected_post_pack_expansion
from wattbot.evidence.post_packer.selective_recovery import run_selective_evidence_recovery
from wattbot.evidence.post_packer.prompt_placement import relocate_post_cue_evidence, CUE
OUT=ROOT/'outputs/research/post_oracle_cp_60q_prep_20261127'
def main():
 OUT.mkdir(parents=True,exist_ok=True)
 data=json.loads((ROOT/'outputs/research/stage18_preflight/stage18_0_20261127/STAGE18_HOLDOUT_ACCOUNTING.json').read_text());protected=set(data['strictest_all_time_repository_audit_of_41_remaining']['strict_zero_touch_remaining_ids'])
 workloads=_load_77q_cohort();assert not (protected & {w['question_id'] for w in workloads})
 train={r['id']:r for r in csv.DictReader((ROOT/'data/raw/train_QA.csv').open(encoding='utf-8-sig'))}
 db=sqlite3.connect(f'file:{lr.FTS.as_posix()}?mode=ro',uri=True);idx=lr.Index(db)
 nodes={nid:{'node_id':nid,'document_id':doc,'page':pg,'kind':kind,'text':txt} for nid,doc,pg,kind,txt in db.execute('SELECT node_id,document_id,page,kind,text FROM node_fts')}
 kind={nid:classify_node_kind(nid,n['kind'],n['text']) for nid,n in nodes.items()};cache={};rows=[];cfg=TREATMENTS['T1_depth192']
 def rank(q):
  if q not in cache:cache[q]=(lr.sqlite_rank(db,q,depth=192),idx.score(q,'BM25L_default')[0][:192])
  return cache[q]
 for i,w in enumerate(workloads):
  qs=w['queries'];hits=[run_per_query_retrieval(*rank(q),cfg,kind_of=kind) for q in qs];agg=aggregate_cross_query_rrf(hits,k=60);tracker=RankTracker()
  for h in hits:tracker.record_query_hits([SimpleNamespace(node_id=x['node_id']) for x in h])
  cands=[SimpleNamespace(node_id=x['node_id'],text=nodes[x['node_id']]['text'],metadata={'document_id':nodes[x['node_id']]['document_id'],'page':nodes[x['node_id']]['page']}) for x in agg];tracker.record_aggregated(cands)
  sel,_=fusion_preserving_select_and_pack_v2([],cands,qs,request_bytes=lambda ss:sum(len((getattr(s,'text','') or '').encode())+64 for s in ss),supplemental_byte_budget=20000,max_supplemental_spans=16,rank_tracker=tracker,c2_requirement_terms=_extract_c2_terms(w['question']))
  sel,_=apply_protected_post_pack_expansion(sel,dense_count=0,node_lookup=nodes,expansion_byte_budget=4000)
  ids={s.node_id for s in sel};docs={nodes[n]['document_id'] for n in ids};txt='\n'.join(nodes[n]['text'] for n in ids);sets={};blocks={}
  for arm,child in [('backbone',False),('CP',True)]:
   recovered,_=run_selective_evidence_recovery(question=w['question'],answer_unit=train.get(w['question_id'],{}).get('answer_unit','is_blank'),visible_doc_ids=sorted(docs),visible_node_ids=sorted(ids),visible_text=txt,fts_db_path=lr.FTS,recovery_byte_budget=4500,max_recovered_spans=3,enable_table_header_v2=True,enable_child_descent_v2=child)
   newids=ids|{r['node_id'] for r in recovered};sets[arm]=newids
   newdocs=docs|{r['document_id'] for r in recovered};gh,gt=_group_recall(newids,w['answer_node_groups']);blocks[arm]={'gold_doc_hits':len(w['gold_docs'] & newdocs),'gold_doc_total':len(w['gold_docs']),'gold_group_hits':gh,'gold_group_total':gt,'selected_ids':sorted(newids),'recovered_ids':[r['node_id'] for r in recovered], 'recovered_blocks':recovered}
   rendered='\n\n'.join(f"[ref_id={r['document_id']}]\n{r['text']}\n[/ref_id={r['document_id']}]" for r in recovered)
   base={'messages':[{'role':'system','content':'system'},{'role':'user','content':txt+'\n\nJSON Answer:'+ ('\n\n'+rendered if rendered else '')}]}
   changed=relocate_post_cue_evidence(base) if arm=='CP' else base
   out=changed['messages'][1]['content'];blocks[arm]['synthetic_prompt_preserved']=all(r['text'] in out and f"[ref_id={r['document_id']}]" in out for r in recovered) and txt in out and out.count(CUE)==1 and (not rendered or arm!='CP' or out.index(rendered)<out.index(CUE))
  baseline_text_losses=[r['node_id'] for r in blocks['backbone']['recovered_blocks'] if not any(r['text'] in nodes[n]['text'] for n in ids) and not any(r['text'] in x['text'] for x in blocks['CP']['recovered_blocks'])]
  row={'baseline_recovered_text_losses':baseline_text_losses,'question_id':w['question_id'],'cohort':w['cohort'],'arms':blocks,'baseline_ids_lost':sorted(sets['backbone']-sets['CP']),'gold_group_losses':[n for n,g in enumerate(w['answer_node_groups']) if any(x in sets['backbone'] for x in g) and not any(x in sets['CP'] for x in g)]};rows.append(row)
  if (i+1)%10==0:print(f'77q {i+1}/77',flush=True)
 q516node=nodes['greenserv2026:sec8:p9']['text'];q516={'source_node':'greenserv2026:sec8:p9','original_span_present':'0.64-0.65' in q516node}
 # Same protected-source synthetic guard, with the real cue and both recovery settings.
 w=train['q516'];base={'messages':[{'role':'system','content':'system'},{'role':'user','content':'[ref_id=greenserv2026]\n'+q516node+'\n[/ref_id=greenserv2026]\n\nJSON Answer:'}]}
 for arm,child in [('backbone',False),('CP',True)]:
  recovered,_=run_selective_evidence_recovery(question=w['question'],answer_unit=w['answer_unit'],visible_doc_ids=['greenserv2026'],visible_node_ids=['greenserv2026:sec8:p9'],visible_text=q516node,fts_db_path=lr.FTS,recovery_byte_budget=4500,max_recovered_spans=3,enable_table_header_v2=True,enable_child_descent_v2=child)
  import copy
  obj=copy.deepcopy(base);obj['messages'][1]['content']+=''.join(f"\n\n[ref_id={r['document_id']}]\n{r['text']}\n[/ref_id={r['document_id']}]" for r in recovered)
  if arm=='CP':obj=relocate_post_cue_evidence(obj)
  q516[arm+'_preserved']='0.64-0.65' in obj['messages'][1]['content'] and q516node in obj['messages'][1]['content']
 summary={}
 for arm in ('backbone','CP'):
  d=sum(x['arms'][arm]['gold_doc_hits'] for x in rows);dt=sum(x['arms'][arm]['gold_doc_total'] for x in rows);g=sum(x['arms'][arm]['gold_group_hits'] for x in rows);gt=sum(x['arms'][arm]['gold_group_total'] for x in rows);full=sum(x['arms'][arm]['gold_group_hits']==x['arms'][arm]['gold_group_total'] and x['arms'][arm]['gold_group_total']>0 for x in rows)
  summary[arm]={'doc_hits':d,'doc_total':dt,'group_hits':g,'group_total':gt,'full_group_questions':full,'synthetic_prompts_preserved':sum(x['arms'][arm]['synthetic_prompt_preserved'] for x in rows)}
 result={'scope':'77q historical retrieval proxy; synthetic serialized prompts, not full native end-to-end CP inference','zero_touch_overlap':0,'summary':summary,'q469':next(x for x in rows if x['question_id']=='q469'),'q516':q516,'node_losses':[x['question_id'] for x in rows if x['baseline_ids_lost']],'gold_group_losses':[x['question_id'] for x in rows if x['gold_group_losses']],'baseline_recovered_text_loss_qids':[x['question_id'] for x in rows if x['baseline_recovered_text_losses']],'rows':rows}
 (OUT/'cp_77q_integrity.json').write_text(json.dumps(result,indent=2))
 print(json.dumps({k:v for k,v in result.items() if k not in ('rows','q469')},indent=2),flush=True)
if __name__=='__main__':main()
