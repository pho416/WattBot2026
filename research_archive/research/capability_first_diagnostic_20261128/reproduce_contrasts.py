import hashlib,json,re,unicodedata,fitz
from pathlib import Path
O=Path('outputs/research/capability_first_diagnostic_20261128');P=Path('data/papers');manifest={x['doc_id']:x for x in json.load(open('data/processed/parse_manifest.json'))['documents']};cache={};sources={}
def page(sid,n):
 key=(sid,n)
 if key not in cache:
  f=P/(sid+'.pdf');h=hashlib.sha256(f.read_bytes()).hexdigest();assert h==manifest[sid]['source_sha256']
  with fitz.open(f) as d:t=re.sub(r'\s+',' ',unicodedata.normalize('NFKC',d[n-1].get_text())).strip()
  cache[key]=(h,t)
 return cache[key]
def passage(id,sid,n,start,end):
 h,t=page(sid,n);i=t.find(start);assert i>=0,(id,'start',start);j=t.find(end,i+len(start));assert j>=0,(id,'end',end);v=t[i:j+len(end)];sources[id]={'source_id':sid,'page':n,'pdf_sha256':h,'passage':v,'normalization':'NFKC and whitespace only; digits preserved','source_independent_of_frozen_59_context':sid in {'deshwal2021','eshratifar2019','wang2019a','hoskins2019'}}
passage('bottleneck','eshratifar2019',5,'Latency Improvement -','3G, 4G, and Wi-Fi networks, respectively.')
# The first end marker belongs to the latency sentence; include the second contiguous sentence.
h,t=page('eshratifar2019',5);i=t.find('Latency Improvement -');k=t.find('3G, 4G, and Wi-Fi networks, respectively.',i);k=t.find('3G, 4G, and Wi-Fi networks, respectively.',k+1);assert k>i;sources['bottleneck']['passage']=t[i:k+len('3G, 4G, and Wi-Fi networks, respectively.')]
passage('average','eshratifar2019',7,'Our proposed method, across different wireless network settings,','while the accuracy loss is less than 2%.')
passage('pca','deshwal2021',5,'For example, PaRMIS has 10%','compared to RL and IL, respectively.')
passage('qsort','deshwal2021',5,'For example, the lowest execution time obtained by PaRMIS','1.6 s and 1.9 s, respectively.')
passage('clock','deshwal2021',4,'Similarly, the Big and Little core clusters','in 100 MHz steps, respectively.')
passage('wang_ranges','wang2019a',4,'Concerning energy efficiency,','3.3× to 8.3×.')
passage('wang_metric','wang2019a',1,'Experimental results show that our implemen- tation','a 8.3× energy efficiency gain over GPU.')
passage('hoskins','hoskins2019',5,'We find that reducing the training set loss','accuracy on the test set.')
passage('guidi','guidiburden2024',6,'The data centers in our sample','a median of 4.5 MW.')
passage('water','li2025b',4,'For electricity gener- ation, the U.S. national average water withdrawal and consumption','3.1 L/kWh [8], respectively.')
passage('energy_carbon','luccioni2024',5,'In total, for all of model experimentation and evaluation,','178.97 kg of CO2eq.')
passage('training_energy','patterson2021',7,'GPT-3 is an autoregressive language model','1287 MWh.')
# Generate each pair from one template and one changed semantic factor.
pairs=[]
def add(cat,source,template,fa,fb,aa,ab,kind='number',fragments=None):
 q1=template.format(factor=fa);q2=template.format(factor=fb);assert fa in q1 and fb in q2 and q1!=q2 and str(aa)!=str(ab);z={'pair_id':f'{cat}_{1+sum(x["capability"]==cat for x in pairs):02d}','capability':cat,'source_passage_id':source,'question_template':template,'factor_a':fa,'factor_b':fb,'question_a':q1,'question_b':q2,'explicit_requirement_phrase_a':fa,'explicit_requirement_phrase_b':fb,'expected_answer_a':str(aa),'expected_answer_b':str(ab),'answer_type':kind,'ambiguity':'explicit'}
 if fragments:
  assert all(x in sources[source]['passage'] for x in fragments),(source,fragments);z['quote_options']={'A':fragments[0],'B':fragments[1]}
 pairs.append(z)
# Statistical roles: minimum/maximum and mean/median.
for source,scope,a,b in [('wang_ranges','the reported CPU energy-efficiency range','104.7','291.4'),('wang_ranges','the reported GPU energy-efficiency range','3.3','8.3'),('clock','the Big-core frequency range','200 MHz','2 GHz'),('clock','the Little-core frequency range','200 MHz','1.4 GHz'),('bottleneck','the three reported latency improvements','8','63'),('bottleneck','the three reported mobile-energy improvements','31','47'),('qsort','the three algorithms’ reported Qsort minimum times','1.2','1.9')]:add('statistical_roles',source,'Within '+scope+', what is the {factor} reported value?','minimum','maximum',a,b)
add('statistical_roles','guidi','For the sampled data centers, what is the {factor} power capacity in MW?','mean','median','13.75','4.5')
# Reported vs derived: same input pair, only requested output changes.
for source,scope,a,b in [('bottleneck','3G and 4G latency improvement factors',63,21),('bottleneck','4G and Wi-Fi latency improvement factors',21,8),('bottleneck','3G and 4G mobile-energy improvement factors',47,41),('bottleneck','4G and Wi-Fi mobile-energy improvement factors',41,31),('average','average energy and latency improvement factors',40,30),('pca','PCA improvement percentages over IL and RL',25,10),('pca','average improvement percentages over IL and RL',23,13),('qsort','minimum execution times for IL and PaRMIS in seconds',1.9,1.2)]:
 a1=str(a);delta=str(round(a-b,10));first=scope.split(' and ')[0];add('reported_vs_derived',source,'From the reported '+scope+', return {factor}.','the first value','the first value minus the second value',a1,delta)
# Measurement boundaries: identical condition and one metric changed.
for network,a,b in [('3G',63,47),('4G',21,41),('Wi-Fi',8,31)]:add('measurement_boundaries','bottleneck',f'For {network} relative to cloud-only, what is the reported {{factor}} improvement factor?','end-to-end latency','mobile energy consumption',a,b)
add('measurement_boundaries','average','Across wireless settings relative to cloud-only, what is the reported average {factor} improvement factor?','end-to-end latency','mobile energy consumption',30,40)
add('measurement_boundaries','wang_metric','Relative to CPU, what is the reported up-to improvement factor in {factor}?','throughput','energy efficiency',63.3,291.4)
add('measurement_boundaries','water','For U.S. electricity generation, what is the estimated national-average water {factor} in L/kWh?','withdrawal','consumption',43.8,3.1)
add('measurement_boundaries','energy_carbon','For model experimentation and evaluation, what is the directly reported total {factor}?','energy','CO2-equivalent emissions','754.66 kWh','178.97 kg CO2eq')
add('measurement_boundaries','training_energy','For GPT-3 training, what is the reported {factor}?','energy consumption','carbon emissions','1287 MWh','552 tCO2e')
# Reference population / condition / comparison baseline.
for source,scope,fa,fb,a,b in [('pca','PCA PHV improvement compared with','RL','IL',10,25),('pca','average PHV improvement compared with','RL','IL',13,23),('qsort','minimum Qsort execution time in seconds for','PaRMIS','RL',1.2,1.6),('bottleneck','end-to-end latency improvement factor for','3G','4G',63,21),('wang_ranges','maximum energy-efficiency improvement relative to','CPU','GPU',291.4,8.3),('wang_ranges','minimum energy-efficiency improvement relative to','CPU','GPU',104.7,3.3),('clock','maximum frequency in GHz for the','Big cores','Little cores',2,1.4),('hoskins','reported accuracy percentage for the','training set','test set',100,'97–98')]:add('reference_populations',source,'What is the '+scope+' {factor}?',fa,fb,a,b)
# Quantifiers: finite explicit population, no inference to larger populations.
for fa,fb,aa,ab in [('all','some','no','yes'),('most','none','yes','no')]:
 add('quantifiers','bottleneck','For the three listed networks, are {factor} of the reported latency improvement factors at least 20×?',fa,fb,aa,ab,'boolean')
for source,scope,threshold,above,below in [
 ('bottleneck','the three reported network-specific latency improvement factors','20',2,1),
 ('bottleneck','the three reported network-specific energy improvement factors','35',2,1),
 ('qsort','the three reported algorithm-specific minimum Qsort times in seconds','1.5',2,1),
 ('wang_ranges','the four reported CPU and GPU energy-efficiency range endpoints','5',3,1),
 ('wang_ranges','the four reported CPU and GPU energy-efficiency range endpoints','200',1,3),
 ('hoskins','the reported training accuracy and the two bounds on test accuracy percentages','99',1,2)]:
 add('quantifiers',source,'Among '+scope+', how many stated values are {factor} '+threshold+'?','at least','at most',above,below)
# Citation relevance: two literal source fragments in the same unchanged passage.
bnA='end-to-end latency achieves 63×, 21×, 8× improvements';bnB='mobile energy consumption achieves 47×, 41×, and 31× improvements'
for net in ('3G','4G','Wi-Fi'):add('citation_relevance','bottleneck',f'Which supplied quotation directly reports the {net} {{factor}} improvement: A or B?','end-to-end latency','mobile energy consumption','A','B','choice',(bnA,bnB))
avgA='30× improvements for end-to-end latency';avgB='40× improvements for mobile energy consumption';add('citation_relevance','average','Which supplied quotation directly reports the average {factor} improvement: A or B?','end-to-end latency','mobile energy consumption','A','B','choice',(avgA,avgB))
pcaA='PaRMIS has 10% and 25% higher PHV than RL and IL for the PCA application';pcaB='PaRMIS achieves 13% and 23% higher PHV compared to RL and IL, respectively'
for comp in ('RL','IL'):add('citation_relevance','pca',f'Which supplied quotation directly states the {comp} comparison {{factor}}: A or B?','for the PCA application','on average','A','B','choice',(pcaA,pcaB))
wa='the CPU by 104.7× to 291.4×';wb='the GPU by 3.3× to 8.3×'
for role in ('lower','upper'):add('citation_relevance','wang_ranges',f'Which supplied quotation gives the {role} energy-efficiency range endpoint relative to {{factor}}: A or B?','CPU','GPU','A','B','choice',(wa,wb))
assert len(pairs)==48
for cat in {x['capability'] for x in pairs}:assert sum(x['capability']==cat for x in pairs)==8
ind=sum(sources[x['source_passage_id']]['source_independent_of_frozen_59_context'] for x in pairs);assert ind>24
out={'schema':'capability-contrast-minimal-pairs-v1','status':'LABELS_FROZEN_BEFORE_DIAGNOSTIC_INFERENCE','protocol_sha256':hashlib.sha256((O/'DIAGNOSTIC_PROTOCOL.md').read_bytes()).hexdigest(),'source_scope':'newly authored questions on permitted corpus PDFs; source-independent means absent from all 59 frozen CP contexts, not independent from model pretraining or unknown historical exposure','independent_source_pair_count':ind,'all_newly_authored_pair_count':len(pairs),'passages':sources,'pairs':pairs,'paid_calls':0}
f=O/'SOURCE_GROUNDED_CONTRASTS.json';f.write_text(json.dumps(out,indent=2,ensure_ascii=False)+'\n');print('pairs',len(pairs),'independent sources',ind,'sha256',hashlib.sha256(f.read_bytes()).hexdigest())
