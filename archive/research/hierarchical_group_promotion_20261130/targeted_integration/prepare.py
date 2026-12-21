"""Source-authenticated manual q029 contextual co-promotion; no model inference."""
import collections,copy,gzip,hashlib,json,re,sys,unicodedata
from pathlib import Path
import fitz
from tokenizers import Tokenizer
R=Path(__file__).resolve().parents[4];P=R/'outputs/research';O=Path(__file__).parent
sys.path[:0]=[str(R),str(P/'hierarchical_group_promotion_20261130')];from builder import _parse_main,_check,occurrence_order,movement,wire_literal_relations,sha,MAX_WIRE_BYTES
from wattbot.common import digest
old={(x['question_id'],x['arm']):x for x in map(json.loads,gzip.open(P/'evidence_aware_promotion_20261130/COUNTERFACTUAL_REQUESTS.jsonl.gz','rt'))};base=old['q029','A']['request'];assert digest(base)==old['q029','A']['canonical_sha256'];msg=base['messages'][1]['content'];a,b,c,pre,blocks,gaps=_parse_main(msg);assert len(blocks)==100
assert sha(blocks[98])=='ad06101b19a09f9c43d7c8bc100feb292194cc69e7a3d0619aa4c8e05dcd9f3f';assert sha(blocks[2])=='6846a4dc0fa11480445c006d206aad619b4ff8dea7b97ca99cd0dabfa41c7a1e';assert sha(blocks[60])=='f32063a59e1431a42adb46f003188bb766f68eb4102827b62044cfc72bd11a33'
manifest={d['doc_id']:d for d in json.load(open(R/'data/processed/parse_manifest.json'))['documents']};assets={}
for name in ('li2025b','strubell2019','luccioni2025a','wu2021b'):
 path=R/'data/papers'/f'{name}.pdf';h=hashlib.sha256(path.read_bytes()).hexdigest();assert h==manifest[name]['source_sha256'];assets[name]={'sha256':h,'path':str(path.relative_to(R))}
# Audit exact source-language anchors rather than source-name equivalence.
norm=lambda s:re.sub(r'\s+',' ',unicodedata.normalize('NFKC',s)).strip()
pdf=fitz.open(R/'data/papers/li2025b.pdf');pg4=norm(pdf[3].get_text());pg5=norm(pdf[4].get_text());definition='electricity water intensity factor (EWIF)';header='Off-site EWIF (L/kWh)';assert definition in pg4 and header in pg5 and '3.142' in pg5
assert definition in norm(blocks[60]) and 'EWIF' in blocks[98] and '3.142' in blocks[98] and 'U.S. Average' in blocks[98]
# Previous whole-block cached scores are authenticated against occurrence/context in target report.
qstats=json.load(open(P/'qwen_continuous_signal_audit_20261129/CONTINUOUS_SIGNAL_RESULTS.json'))['contexts'];assert qstats['q029']['bindings_verified']==100
TOK=Tokenizer.from_file(str(R.parent/'wattbot_external/runtime/m1_scn_tokenizer/m1_scn_tokenizer.json'))
new=[];stats=[]
# LD and LDW keep Li table at slot 1. LDW keeps the AWS short operand at slot 2, as in LW.
for arm,ids in [('LD',[98,60]),('LDW',[98,2,60])]:
 order=ids+[i for i in range(100) if i not in ids];text=msg[:a]+pre+''.join(blocks[i]+gaps[j] for j,i in enumerate(order))+msg[b:];_check(msg,text,order,set(ids),(a,b,c),blocks,gaps);body=copy.deepcopy(base);body['messages'][1]['content']=text;assert body['messages'][0]==base['messages'][0] and {k:v for k,v in body.items() if k!='messages'}=={k:v for k,v in base.items() if k!='messages'}
 wire=json.dumps(body,ensure_ascii=False).encode();assert len(wire)<MAX_WIRE_BYTES;tokens=sum(len(TOK.encode(m['content'],add_special_tokens=False).ids) for m in body['messages']);assert tokens+8192<1048576
 pos={i:j for j,i in enumerate(order)};moved,lens=movement(blocks,order);d=sum(lens[i]*moved[i] for i in range(len(blocks)))/(sum(lens)**2)
 r={'question_id':'q029','arm':arm,'canonical_sha256':digest(body),'wire_sha256':hashlib.sha256(wire).hexdigest(),'request':body};new.append(r)
 stats.append({k:v for k,v in r.items() if k!='request'}|{'active_1based':[i+1 for i in ids],'positions_1based':{str(i+1):pos[i]+1 for i in (2,3,29,52,59,60,91,98)},'table_definition_distance':abs(pos[98]-pos[60]),'table_aws_distance':abs(pos[98]-pos[2]),'kendall':sum(order[i]>order[j] for i in range(100) for j in range(i+1,100)),'d_token_proxy':d,'changed_occurrences':sum(pos[i]!=i for i in range(100)),'wire_bytes':len(wire),'message_tokens_local':tokens,'checks':{'strict_reparse':True,'block_multiset_multiplicity':True,'fixed_regions_and_separators':True,'table_intact':True,'nonpromoted_order':True,'score_bindings_reused':True,'semantic_dependency_closure':'not verified','diagnostic_link':'source-verified EWIF definition and table, not producer-authenticated atomic dependency'}})
# Authenticate independently scored short and long q025 wire blocks; do not infer scores for spans.
base25=old['q025','A']['request'];b25=_parse_main(base25['messages'][1]['content'])[4];rel25=wire_literal_relations(b25);q25=[]
for i in (0,1,14,15):
 r=next(x for x in qstats['q025']['full_ranking'] if x['original_position']==i+1);q25.append({'occurrence':i+1,'source':r['source_tag'],'body_sha256':sha(b25[i]),'whole_emitted_unit_score':r['score'],'rank':r['score_rank'],'unique_literal_parent_1based':[j+1 for j in rel25[i]['parents']],'producer_authenticated_parent':False,'wording':'corporate PPA share' if i in (0,1) else 'corporate renewable capacity share'})
assert rel25[0]['parents']==[1] and rel25[14]['parents']==[15] and 'PPAs purchased by corporations worldwide' in norm(b25[0]) and 'renewable energy capacities' in norm(b25[14])
# q004 literal row, caption and header offsets are source-located, not independently scored.
frozen=next(x for x in map(json.loads,gzip.open(P/'cp_full60_stability_prep_20261128/FROZEN_60_PINNED_REQUESTS.jsonl.gz','rt')) if x['question_id']=='q004');b4=_parse_main(frozen['request']['messages'][1]['content'])[4];s=b4[38];row='NAS P100x8 1515.43 274,120 656,347 626,155 $942,973–$3,201,722';head='Model Hardware Power (W) Hours kWh·PUE CO2e Cloud compute cost';caption='Table 3: Estimated cost of training a model in terms of CO2 emissions (lbs)';assert row in s and head in s and caption in s
spdf=fitz.open(R/'data/papers/strubell2019.pdf');p4=norm(spdf[3].get_text());assert norm(row) in p4 and norm(head) in p4
span_scores=[json.loads(l) for l in open(P/'cp_transfer_audit_20261129/WP2_SPAN_SCORES.jsonl')];saved=next(x for x in span_scores if x['id']=='q004_table_row_NAS');span_cohort=json.load(open(P/'cp_transfer_audit_20261129/WP2_SPAN_COHORT.json'))['pairs'];probe=next(x for x in span_cohort if x['pair_id']=='q004_table_row_NAS')['evidence_text'];assert hashlib.sha256(probe.encode()).hexdigest()==saved['evidence_sha256'];assert probe not in s
q4={'occurrence':39,'block_sha256':sha(s),'literal_row':row,'row_offsets_in_block':[s.index(row),s.index(row)+len(row)],'header_offsets_in_block':[s.index(head),s.index(head)+len(head)],'caption_offsets_in_block':[s.index(caption),s.index(caption)+len(caption)],'row_and_header_match_hash_verified_pdf_page':4,'whole_block_score':next(x['score'] for x in qstats['q004']['full_ranking'] if x['original_position']==39),'historical_probe_score':saved['score'],'historical_probe_exact_wire_span':False,'historical_probe_evidence_sha256':saved['evidence_sha256'],'new_fine_score':None,'source_native_extraction_producer_binding':'not authenticated on frozen wire'}
with gzip.open(O/'LD_LDW_REQUESTS.jsonl.gz','wt',encoding='utf8') as f:
 for x in new:f.write(json.dumps(x,ensure_ascii=False)+'\n')
(O/'LOCALIZATION_AND_INTEGRITY.json').write_text(json.dumps({'source_assets':assets,'q029_source_link':{'definition_pdf_page':4,'table_pdf_page':5,'definition_anchor':definition,'table_header_anchor':header,'table_value':'3.142','authenticated_relation':'same hash-verified source explicitly defines EWIF and labels the table EWIF column','structural_binding':'no producer-authenticated block-to-node or parent relation; case-specific manual diagnostic association only','dependencies_unverified':True},'q029_counterfactuals':stats,'q025_fine_units':q25,'q004_native_row':q4,'no_new_qwen_inference':True},indent=2,ensure_ascii=False)+'\n')
for x in stats:print(x['arm'],x['canonical_sha256'],x['positions_1based'],'distances',x['table_definition_distance'],x['table_aws_distance'],'kendall',x['kendall'])
