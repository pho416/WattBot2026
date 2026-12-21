import json,gzip,re,hashlib,sys
sys.path.insert(0,'/tmp/claude-1013');from ld import C,inv,blocks,question,R
sha=lambda s:hashlib.sha256(s.encode()).hexdigest()
def gb(q):
    u=C[q]['request']['messages'][1]['content'];ctx=u.index('\n\nContext:')+len('\n\nContext:');cue=u.rindex('JSON Answer:')
    return [p for p in re.split(r'(?<=\n---\n)(?=\[ref_id=)',u[ctx:cue]) if p.strip()]
# role: S direct answer-bearing; O necessary operand; P partial; C plausible competing scope/measure (never an error label); H topical hard negative
spec={'q052':('inv',[(5,'S','long prose+Table 2 mean 2.907 and range endpoint 2.9'),(9,'S','short prose: image generation mean 2.9kWh'),(87,'S','recovered Table 2 caption plus prose 2.9kWh'),(23,'C','least-efficient single image-generation model 11.49 kWh: different statistic'),(71,'H','same-paper long Fig.2/modality text, no answer quantity'),(31,'H','IEA image-generation 55 trillion images/100 TWh: topical')]),
'q183':('inv',[(3,'S','long prose+Table 2 mean 2.907'),(4,'S','short prose mean 2.9kWh'),(2,'P','relative 60x vs text generation 0.047; incomplete'),(0,'C','IEA 1.7 Wh per task: different source/unit/scope'),(10,'C','least-efficient model 11.49 kWh: different statistic'),(26,'H','MLPerf workload insights long block')]),
'q029':('inv',[(2,'O','Amazon global WUE 0.18 L/kWh short'),(3,'O','Amazon WUE 0.18 L/kWh embedded in long page block'),(59,'O','Li U.S. average consumption ~3.1 L/kWh prose short'),(98,'O','Li structured table: U.S. average EWIF 3.142 L/kWh (10k chars)'),(52,'C','Han U.S.-level WUE 0.14 L/kWh: different quantity/scope'),(25,'H','Bolaos Table 5 water intensity by source: topical')]),
'q004':('inv',[(0,'S','Llama 3 11,390 t = over 40x the five-cars estimate'),(38,'O','Strubell Table 3 NAS 626,155 lbs CO2e: underlying basis figure'),(33,'C','Patterson 88X smaller actual NAS emissions: different ratio'),(30,'H','five-cars misinterpretation, no figures'),(2,'H','Morrison long block, embodied-emissions discussion')]),
'q009':('inv',[(0,'O','GPT-3 training 1.29 GWh'),(31,'O','GPT-3 training 1,287 MWh'),(33,'C','household baseline implied ~12,000 kWh: plausible alternative baseline'),(25,'C','6.7 million households at 1.8% US electricity: indirect plausible baseline'),(48,'H','GPT-3 inference 0.4 kWh per 100 pages: topical')]),
'q025':('gb',[(0,'S','direct statement: almost 30% of PPAs'),(14,'C','Wu: four companies 30% of cumulative corporate renewable capacity: plausible related measure')]),
'q171':('gb',[(18,'S','direct statement: every state requires 100,000 gpd to register'),(39,'C','GLC reporting trigger level 100,000 gpd: related threshold, different regime')])}
pairs=[]
for q,(mode,items) in spec.items():
    B=blocks(q)[1] if mode=='inv' else None;G=gb(q) if mode=='gb' else None
    for o,role,note in items:
        t=B[o]['text'] if B else G[o]
        pairs.append({'pair_id':f'{q}_{mode}{o}','question_id':q,'question':question(q),'candidate_index':o,'index_basis':'wire block ordinal' if B else 'parsed wire segment index','role':role,'role_note':note,'evidence_text':t,'evidence_sha256':sha(t),'question_sha256':sha(question(q)),'chars':len(t)})
assert len(pairs)<=32,len(pairs)
D={'frozen_before_scoring':True,'n_pairs':len(pairs),'source':'exact emitted blocks from exposed frozen CP requests (cp_full60_stability_prep FROZEN_60_PINNED_REQUESTS); text includes the [ref_id] tag and separator exactly as emitted',
'sampling_caveat':'Candidate sets are hand-sampled subsets of each wire (5-7 blocks per question); ranks are within-sample only, not full-context ranks.',
'roles':{'S':'directly answer-bearing','O':'necessary operand for a derived answer','P':'partial/relative support','C':'scientifically plausible competing measurement/scope; NEVER counted as an error in either direction; ranks reported descriptively','H':'topical hard negative: same topic/source family, lacks the requested quantity/operand'},
'primary_metric':'within-question pairwise: every (S or O) candidate vs every H candidate; strict win if score(S/O)>score(H) beyond 1e-6, tie within 1e-6, loss otherwise. Common scored subset across A,B,C,D; coverage reported separately; missing not counted wrong.',
'secondary':['top-1 role within each question (is top candidate S/O/C vs H/P)','rank of each S/O/C/P candidate','S/O vs C descriptive ordering only','long (>2000 chars) vs short strata','score vs token length correlation','C vs D paired outcomes'],
'gold_note':'Roles were annotated from exposed gold references and visible text for analysis only; the scorers receive only question text and evidence text. Reference mismatches are not treated as errors.',
'scorer_input':'question + evidence_text only; no QIDs, roles, gold, ref labels beyond the ref_id tag that is part of emitted evidence',
'instructions':'frozen C and D from utility_reranker_diagnostic_20261129/FROZEN_OBJECTIVES.md, unmodified','pairs':pairs}
json.dump(D,open('outputs/research/cp_transfer_audit_20261129/FROZEN_CP_COHORT.json','w'),indent=1)
import collections;print(len(pairs),collections.Counter(p['role'] for p in pairs),sorted(p['chars'] for p in pairs))
