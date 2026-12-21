import json,re,hashlib
from pathlib import Path
O=Path('outputs/research/capability_first_diagnostic_20261128');p=O/'ATTRIBUTION_PACKET_NO_GOLD.json';data=json.loads(p.read_text());pat={
('q025','luccioni2025a'):r'In 2020, Amazon, Microsoft, Meta, and\s+Google alone accounted for almost 30% of all PPAs purchased by\s+corporations worldwide',
('q025','wu2021b'):r'Amazon.{0,350}?30%.{0,120}?globally',
('q134','luccioni2025c'):r'having an exchange.{0,130}?10\s+times more.{0,60}?standard keyword search',
('q134','vanderbauwhede2024'):r'AI-generated answers.{0,180}?60-70×',
('q190','zschache2025'):r'energy\s+consumption.{0,140}?CodeCarbon\s+package',
('q190','morrison2025'):r'In our inference experiments.{0,120}?CodeCarbon'}
labels={('q025','luccioni2025a'):('direct support','The source reports the requested corporate PPA share.'),('q025','wu2021b'):('scope mismatch','The source discusses purchased renewable-energy capacity, not count/share of PPAs.'),('q134','luccioni2025c'):('direct support','The passage reports the popular ten-times claim; it is not a validation of that claim.'),('q134','vanderbauwhede2024'):('direct support','The passage reports the separate 60–70× aggregate energy estimate.'),('q190','zschache2025'):('direct support','The source names CodeCarbon for inference energy and runtime.'),('q190','morrison2025'):('corroboration','A separate study names CodeCarbon for inference energy; it is useful independent corroboration.')}
spans={}
for (q,sid),pattern in pat.items():
 m=re.search(pattern,data[q]['source_blocks'][sid],re.I|re.S)
 if not m:raise ValueError((q,sid))
 spans[(q,sid)]=m.group(0)
phrases={'q025':'all Power Purchase Agreements (PPAs) purchased by corporations worldwide','q190':'measure energy consumption during inference runs','q134':'popular ten-times claim'}
ann=[]
for q,case in data.items():
 assert phrases[q] in case['question']
 for s in case['samples']:
  for sid in s['refs']:
   label,rationale=labels[(q,sid)]
   if q=='q190' and sid=='morrison2025' and 'another snippet' in s['explanation'].lower():label='direct support';rationale='The explanation separately states this second study used CodeCarbon for cumulative inference energy.'
   phrase='full AI augmentation' if q=='q134' and sid=='vanderbauwhede2024' else phrases[q];assert phrase in case['question']
   ann.append({'question_id':q,'sample_index':s['index'],'source_id':sid,'label':label,'question_phrase':phrase,'source_excerpt':spans[(q,sid)],'rationale':rationale,'source_reference_is_not_gold_label':True})
f=O/'ATTRIBUTION_LABELS.json';f.write_text(json.dumps({'packet_sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'label_scope':'16 citations on 9 adaptive-window responses; single reviewer had prior gold exposure, not independent blind annotation','labels':ann},ensure_ascii=False,indent=2)+'\n');print('labels',len(ann),'sha256',hashlib.sha256(f.read_bytes()).hexdigest())
