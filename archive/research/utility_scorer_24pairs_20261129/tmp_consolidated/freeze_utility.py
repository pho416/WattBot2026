import json,hashlib
from pathlib import Path
O=Path('outputs/research/utility_scorer_24pairs_20261129');d=json.load(open('outputs/research/capability_first_diagnostic_20261128/SOURCE_GROUNDED_CONTRASTS.json'));p=d['passages']; specs={
'statistical_quantity':[
('What is the median capacity of the sampled data centers?','guidi','qsort'),('What is the mean capacity of the sampled data centers?','guidi','clock'),('What is the lowest execution time PaRMIS obtained for Qsort?','qsort','pca'),('What was the reported average end-to-end latency improvement across network settings?','average','bottleneck')],
'measurement_scope':[
('What energy-efficiency range was reported relative to CPU?','wang_ranges','wang_metric'),('What frequency range is supported by the Little core cluster?','clock','wang_ranges'),('What test-set accuracy is reported after reducing training loss?','hoskins','pca'),('What improvements in end-to-end latency were reported for individual wireless networks?','bottleneck','average')],
'reported_derived':[
('What reported 3G end-to-end latency improvement was measured?','bottleneck','average'),('What reported overall mean energy improvement was achieved across networks?','average','bottleneck'),('What was the reported lowest RL execution time for Qsort?','qsort','pca'),('What was the reported median rather than mean data-center capacity?','guidi','energy_carbon')],
'operands_benchmark':[
('What values are needed to compare U.S. electricity water withdrawal with consumption?','water','guidi'),('What values are needed to compare PaRMIS and RL lowest Qsort execution times?','qsort','pca'),('What values are needed to compare training and test accuracy?','hoskins','average'),('What values are needed to compare energy efficiency against CPU and GPU?','wang_ranges','wang_metric')],
'answer_vs_topic':[
('What energy and carbon totals were reported for model experimentation and evaluation?','energy_carbon','training_energy'),('What energy was estimated for GPT-3 training?','training_energy','energy_carbon'),('What U.S. electricity water consumption intensity was estimated?','water','guidi'),('What is the minimum power capacity of data centers in the sample?','guidi','water')],
'qualifier_citation':[
('What accuracy loss was reported together with the average network improvements?','average','bottleneck'),('What throughput improvement upper bound was reported relative to CPU?','wang_metric','wang_ranges'),('What water withdrawal intensity was reported for U.S. electricity generation?','water','energy_carbon'),('What energy efficiency range was reported for the GPU?','wang_ranges','clock')]}
rows=[]
for cat,items in specs.items():
 for n,(q,a,b) in enumerate(items,1):
  records=[]
  for key in (a,b):
   x=p[key];t=x['passage'];records.append({'source_id':x['source_id'],'pdf_sha256':x['pdf_sha256'],'page':x['page'],'text':t,'sha256':hashlib.sha256(t.encode()).hexdigest()})
  rows.append({'id':cat+'_'+str(n),'category':cat,'question':q,'positive':records[0],'negative':records[1],'label_rationale':'positive directly reports requested fact(s); negative contains related but different measure or scope','ambiguity':'strict; uncertain benchmark wording should be revisited if alternative support emerges'})
out={'predeclared':True,'design_limitations':'Source passages and question themes were exposed in earlier studies; negative passages are sometimes coarse rather than hard negatives. Source wording reused exactly. Four pairs per category; repeated passages make observations dependent.','pairs':rows,'ambiguous_cases':'none labeled as strict when alternative support identified; no independent ambiguous set prepared','evaluation':'strict positive score > negative = win, equal within 1e-6 = tie, lower = loss; common all-four subset, do not count missing; objectives frozen in FROZEN_OBJECTIVES.md','repeat_subset':['statistical_quantity_1','measurement_scope_1']};(O/'FROZEN_24_PAIRS.json').write_text(json.dumps(out,indent=2,ensure_ascii=False)+'\n');print(len(rows),hashlib.sha256((O/'FROZEN_24_PAIRS.json').read_bytes()).hexdigest())
