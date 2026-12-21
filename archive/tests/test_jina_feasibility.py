import json
from pathlib import Path
from repro.jina_feasibility.run_offline import lexical, compare


def test_lexical_baseline_and_ties():
    assert lexical('one one two', 'one one two') == 1.0
    assert lexical('one', 'two') == 0.0
    assert compare(.8,.7)=='positive'
    assert compare(.7,.8)=='negative'
    assert compare(.8,.8+1e-8)=='tie'


def test_curated_sets_are_disjoint_and_categories_complete():
    data=json.loads(Path('archive/repro/jina_feasibility/pairs.json').read_text())
    cases=data['cases'];amb=data['ambiguous_diagnostics']
    assert len({c['id'] for c in cases+amb})==len(cases)+len(amb)
    assert {c['category'] for c in cases}=={'scope','statistical_quantity','entity','time','units','numerical_meaning','operand_order','reported_vs_derived','causality'}
    assert all(len({c['anchor'],c['positive'],c['negative']})==3 for c in cases)
    assert all('ambiguity' in c and 'negative' not in c for c in amb)
