from policy import equivalent,groups,replay

def sample(v,u='household-years',ex='The residential value is 119.5.',a=None,r="['source']",ok=True):return {'parsed':{'answer_value':v,'answer_unit':u,'explanation':ex,'answer':a or f'The value is {v}.','ref_id':r},'parse_ok':ok}

def test_exact_decimal_equivalence():
 a=sample('119.50');b=sample('119.5');assert equivalent(a,b);assert replay([a,b,a])['used']==3

def test_numerical_scope_and_type_guards():
 for a,b in [('2.9','2.907'),('40','40.1056'),('119.3','119.5'),('119','119.5'),('[117,129]','119.5'),('is_blank','0')]:assert not equivalent(sample(a),sample(b))
 assert not equivalent(sample('2.0',u='kWh'),sample('2',u='MWh'))
 assert not equivalent(sample('2.0',ex='population A: 2 kWh'),sample('2',ex='population B: 2 kWh'))
 assert not equivalent(sample('2.0',u='boolean'),sample('2',u='boolean'))

def test_fallback_and_no_chain():
 assert replay([sample('1'),sample('2'),sample('3')])['complete'] is False
 assert replay([sample(str(i)) for i in range(1,6)])['selected_index']==0
 a=sample('1.0',ex='One 1.0',a='1.0');b=sample('1',ex='One 1.0',a='1');c=sample('1',ex='Different 1',a='1');assert len(groups([a,b,c]))==2
