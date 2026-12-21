import json,random
from pathlib import Path
P=Path(__file__).parent
def test_frozen_strata_selection_and_guards():
 x=json.loads((P/'SCREEN_COHORT.json').read_text());assert x['n_population']==59 and x['n_selected']==26
 assert x['S_random_sample']==sorted(random.Random(20261130).sample(sorted(x['S_eligible']),10))
 assert set(x['F'])|set(x['U'])|set(x['S_random_sample'])|set(x['NA_guards'])|set(x['explicit_guards'])==set(x['selected_ids'])
 assert {'q004','q025','q061','q112','q150'}<=set(x['selected_ids']) and 'q057' not in x['selected_ids']
 assert all(d['consumed'] in (3,4,5) for d in x['strata_details'])
