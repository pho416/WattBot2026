import copy,hashlib,math
import pytest
from wattbot.common import digest
from repro.post_oracle import constrained_evidence_ordering as c

def req():return {'model':'unchanged','messages':[{'role':'system','content':'sys'},{'role':'user','content':'Question: q\n\nContext:\n[ref_id=a] first\n[ref_id=b] second\n[ref_id=c] third\n\nReturn STRICT JSON\n[ref_id=v; source_type=raster_figure] figure\n[/ref_id=v]\n\nJSON Answer:'}]}
def receipt(r):
 _,audit=c.order_constrained(r,question='q',answer_unit='is_blank',mode='salience');proof=[]
 for x in audit['occurrences']:
  proof.append({'occurrence':x['index'],'block_sha256':x['sha256'],'segment':x['segment'],'ref_id':x['ref_id'],'source_node_ids':['node-'+str(x['index'])],'source_sha256':'a'*64,'dependency_node_ids':[],'atomic_group_complete':True,'dependency_closure_complete':True,'no_external_dependencies':True})
 return {'schema':'cp-direct-emission-atomic-v1','request_sha256':digest(r),'producer_authenticated':True,'units':proof}

def test_default_off_and_missing_metadata_protect():
 r=req();o,m=c.order_constrained(r,question='q',answer_unit='is_blank');assert o==r and not m['changed'];o,m=c.order_constrained(r,question='q',answer_unit='is_blank',mode='salience');assert o==r and m['protected']==4 and m['movable']==0

def test_verified_region_order_and_structural_barriers(monkeypatch):
 r=req();p=receipt(r);monkeypatch.setattr(c,'_salience_score',lambda text,q,u: {'first':1,'second':3,'third':2}.get(next((s for s in ['first','second','third'] if s in text),''),0));a,m=c.order_constrained(r,question='q',answer_unit='is_blank',mode='salience',emission_receipt=p);s=a['messages'][1]['content'];assert s.index('second')<s.index('third')<s.index('first')<s.index('Return STRICT JSON')<s.index('figure');assert m['movable']==3 and m['protected']==1 and m['scored']==3 and m['changed'];assert s.count('[ref_id=')==4;assert a['messages'][0]==r['messages'][0]

def test_ties_duplicates_dependencies_and_invalid_scores():
 r=req();p=receipt(r);a,m=c.order_constrained(r,question='q',answer_unit='is_blank',mode='jina',emission_receipt=p,jina_scorer=lambda q,t:[1.0]*len(t));assert a==r and m['scored']==3
 a,m=c.order_constrained(r,question='q',answer_unit='is_blank',mode='jina',emission_receipt=p,jina_scorer=lambda q,t:[math.nan]*len(t));assert a==r and not m['scored']
 p['units'][1]['dependency_node_ids']=['external'];a,m=c.order_constrained(r,question='q',answer_unit='is_blank',mode='jina',emission_receipt=p,jina_scorer=lambda q,t:[2.0]*len(t));assert a==r and m['reason_counts']['dependency_outside_atomic_unit']==1
 p=receipt(r);p['units'].append(copy.deepcopy(p['units'][0]));a,m=c.order_constrained(r,question='q',answer_unit='is_blank',mode='salience',emission_receipt=p);assert m['reason_counts']['duplicate_attestation']==1

def test_receipt_request_binding_and_corrupted_hash():
 r=req();p=receipt(r);p['request_sha256']='bad';a,m=c.order_constrained(r,question='q',answer_unit='is_blank',mode='salience',emission_receipt=p);assert a==r and m['protected']==4
 p=receipt(r);p['units'][0]['block_sha256']='bad';a,m=c.order_constrained(r,question='q',answer_unit='is_blank',mode='salience',emission_receipt=p);assert m['reason_counts']['attestation_identity_mismatch']==1

def test_jina_scorer_enforces_limit_and_finite():
 np=pytest.importorskip('numpy')
 class Tok:
  def encode(self,v,**kw):return list(v)
 class M:
  tokenizer=Tok();max_seq_length=10
  def encode(self,texts,**kw):assert kw['task']=='text-matching';return np.array([[1,0],[1,0],[0,1]])
 assert c.jina_text_matching_scores(M(),'q',['a','b'])==[1.0,0.0]
 with pytest.raises(ValueError):c.jina_text_matching_scores(M(),'question too long',['a','b'])
def test_certified_multi_occurrence_group_moves_intact_and_missing_member_protects():
 r=req();p=receipt(r)
 for i in (0,1):p['units'][i]['atomic_group_id']='g';p['units'][i]['group_member_occurrences']=[0,1]
 p['units'][0]['dependency_node_ids']=['node-1']
 # Group [0,1] may move as a single unit relative to unit 2, never internally.
 o,m=c.order_constrained(r,question='q',answer_unit='is_blank',mode='jina',emission_receipt=p,jina_scorer=lambda q,t:[0.0,1.0]);s=o['messages'][1]['content'];assert s.index('third')<s.index('first')<s.index('second') and m['scored']==3
 p['units'].pop(1);o,m=c.order_constrained(r,question='q',answer_unit='is_blank',mode='jina',emission_receipt=p,jina_scorer=lambda q,t:[0.0]*len(t));assert o==r and m['protected']>=3
def test_identical_duplicate_occurrences_preserve_multiplicity_and_order():
 r=req();r['messages'][1]['content']=r['messages'][1]['content'].replace('[ref_id=b] second','[ref_id=a] first');p=receipt(r);o,m=c.order_constrained(r,question='q',answer_unit='is_blank',mode='jina',emission_receipt=p,jina_scorer=lambda q,t:[1.0,1.0,2.0]);s=o['messages'][1]['content'];assert s.count('[ref_id=a] first')==2;assert s.index('third')<s.index('first');assert m['scored']==3

def test_protected_visual_needs_complete_emitter_attestation():
 r=req();p=receipt(r);o,m=c.order_constrained(r,question='q',answer_unit='is_blank',mode='salience',emission_receipt=p);assert m['reason_counts']['protected_complex_structure']==1
