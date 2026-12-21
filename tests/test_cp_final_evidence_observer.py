import copy,gzip,hashlib,json
from pathlib import Path
from types import SimpleNamespace
from wattbot.pipeline import assembly
from wattbot.evidence.lineage import LineageRecorder
from wattbot.common import digest

def test_stage_observation_only_copies_existing_metadata():
 r=LineageRecorder(observe_final_evidence=True);n=SimpleNamespace(node_id='paper:sec1:p2:s3',text='actual text',metadata={'document_id':'paper','page':2,'source_sha256':'abc','paragraph_id':'paper:sec1:p2','parent_id':'paper:sec1:p2'})
 r.record_search('query',5,[n]);r.record_packer([], [n], [n], {'audit':[{'node_id':n.node_id,'decision':'included','agg_rank':2,'query_ranks':{0:2},'utility':0.5}]});r.observe_stage_receipt('c2',{'selected_source_spans':[{'document_id':'paper','source_span_id':'span','source_sha256':'abc','text':'never logged'}]});assert r.locators[n.node_id]['parent_id']=='paper:sec1:p2';assert r.observed_packer_audits[0]['agg_rank']==2;assert 'text' not in str(r.observed_stage_receipts)

def test_assembly_optin_identical_with_recovery_and_visual(monkeypatch):
 def recover(base,**kw):
  b=copy.deepcopy(base);b['messages'][1]['content']+='\n[ref_id=paper]\n(Selective recovery [T_off_passage_child_descent]: paper:sec1:p2:s3, p.2)\nchild\n[/ref_id=paper]\n[ref_id=paper]\nV1 Comparative Visual Extraction (paper::fig1):\n{}\n[/ref_id=paper]';return b,{'selected_node_ids':['paper:sec1:p2:s3']}
 monkeypatch.setattr(assembly,'_apply_rv2_over_base',recover)
 req={'model':'test','messages':[{'role':'system','content':'x'},{'role':'user','content':'Question: x\n\nContext:\n[ref_id=paper] A\n\nReturn STRICT JSON\n\nJSON Answer:'}]};kw=dict(qid='s',question='x',answer_unit='is_blank',visible_node_ids=[],visual_record={'figure_id':'paper::fig1','v1_evidence':{'observations':['x']}});off,ro=assembly.assemble_cp(req,**kw);rec=LineageRecorder(observe_final_evidence=True);on,r=assembly.assemble_cp(req,evidence_observer=rec,**kw);assert on==off and assembly.wire_bytes(on)==assembly.wire_bytes(off) and 'final_evidence_observer' not in ro
 m=r['final_evidence_observer'];assert m['request_sha256']==digest(on) and m['wire_sha256']==hashlib.sha256(assembly.wire_bytes(on)).hexdigest();assert len(m['blocks'])==3;assert m['blocks'][1]['emitted_recovery']['node_id']=='paper:sec1:p2:s3';assert m['blocks'][2]['emitted_visual_id']=='paper::fig1';assert m['blocks'][1]['upstream_node_binding']=='paper:sec1:p2:s3';assert m['blocks'][0]['upstream_node_binding'] is None and m['blocks'][2]['upstream_node_binding'] is None;raw=on['messages'][1]['content'].encode();assert all(hashlib.sha256(raw[x['message_utf8_start']:x['message_utf8_end']]).hexdigest()==x['sha256'] for x in m['blocks'])

def test_59_frozen_wire_observer_is_read_only():
 p=Path('outputs/research/cp_full60_stability_prep_20261128');qs={x['question_id'] for x in json.loads((p/'STABILITY_59_F1_RESULTS.json').read_text())['questions']};rows=[x for x in map(json.loads,gzip.open(p/'FROZEN_60_PINNED_REQUESTS.jsonl.gz','rt')) if x['question_id'] in qs];assert len(rows)==59
 for row in rows:
  b=row['request'];orig=assembly.wire_bytes(b);off=LineageRecorder().final_evidence_manifest(b);on=LineageRecorder(observe_final_evidence=True).final_evidence_manifest(b);assert off is None and on.get('status')!='observer_failed' and len(on['blocks'])>0;assert assembly.wire_bytes(b)==orig and on['wire_sha256']==hashlib.sha256(orig).hexdigest() and on['request_sha256']==row['canonical_sha256'];assert sum('source_type' in v['literal_tag_attributes'] for v in on['blocks'])==b['messages'][1]['content'].count('source_type=raster_figure')

def test_observer_reports_unavailable_upstream_and_serialization_binding_separately():
 r=LineageRecorder(observe_final_evidence=True);node=SimpleNamespace(node_id='n1',text='source',metadata={'document_id':'paper','page':2});r.record_search('question',1,[node]);req={'messages':[{'role':'system','content':'x'},{'role':'user','content':'\n\nContext:\n[ref_id=paper] source\n\nReturn STRICT JSON\n\nJSON Answer:'}]};m=r.final_evidence_manifest(req);assert m['coverage']['upstream_fields_observed']['page']==1;assert m['coverage']['missing_in_observed_upstream_locators']['source_sha256']==1;assert m['coverage']['upstream_nodes_without_authenticated_final_binding']==['n1'];assert m['blocks'][0]['upstream_node_binding_status']=='unknown_no_authenticated_emission_link'

def test_unknown_tag_fails_observer_without_altering_request():
 r=LineageRecorder(observe_final_evidence=True);req={'messages':[{'role':'system','content':'x'},{'role':'user','content':'\n\nContext:\n[ref_id=bad/id] text\n\nReturn STRICT JSON\n\nJSON Answer:'}]};before=copy.deepcopy(req);m=r.final_evidence_manifest(req);assert m['status']=='observer_failed' and req==before
