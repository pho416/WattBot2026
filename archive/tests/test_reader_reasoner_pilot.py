import copy,json,pytest
from repro.reader_reasoner.pilot import make_reader,assemble_reasoner,CUE

def body():
 return {'model':'model','messages':[{'role':'system','content':'native rules'}, {'role':'user','content':'Instructions\n\nContext:\n[ref_id=alpha] The mean is approximately 2.9 kWh in 2020.\n---\n[ref_id=beta] The median is 2.9 kWh in 2021.\n\nReturn STRICT JSON\n[ref_id=visual]\nLegend: four different visual categories.\n[/ref_id=visual]\n\nJSON Answer:'}], 'max_tokens':8192}

def test_reader_preserves_entire_native_user_and_base():
 base=body();old=copy.deepcopy(base);r=make_reader(base);assert base==old and r['messages'][1]['content'].count(base['messages'][1]['content'])==1 and r['model']==base['model']

def test_reasoner_inserts_only_valid_grounded_excerpts_before_cue():
 base=body();old=copy.deepcopy(base);raw=json.dumps({'observations':[{'ref_id':'alpha','quote':'The mean is approximately 2.9 kWh in 2020.'},{'ref_id':'visual','quote':'Legend: four different visual categories.'}]});r,receipt=assemble_reasoner(base,raw);assert base==old and r['messages'][0]==base['messages'][0] and r['messages'][1]['content'].endswith(CUE) and receipt['observation_count']==2

def test_wrong_source_or_altered_quote_fails_closed():
 for ref,quote in [('beta','The mean is approximately 2.9 kWh in 2020.'),('alpha','The mean is exactly 2.9 kWh in 2020.')]:
  with pytest.raises(ValueError):assemble_reasoner(body(),json.dumps({'observations':[{'ref_id':ref,'quote':quote}]}))

def test_extra_fields_and_huge_notes_rejected():
 with pytest.raises(ValueError):assemble_reasoner(body(),json.dumps({'observations':[],'answer':'2.9'}))
 with pytest.raises(ValueError):assemble_reasoner(body(),'x'*5000)
