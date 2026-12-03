"""Document a known closed-workstream bug; production behavior intentionally unchanged."""
import pytest
from repro.m1_scn.evaluate_phase_b2 import _norm_pdf

@pytest.mark.xfail(strict=True,reason='Known B2 helper strips comma-grouped digits; closed workstream, no behavior fix authorized')
@pytest.mark.parametrize('a,b',[
    ('391,509 MWh','391,123 MWh'),
    ('70,000 kWh','70,999 kWh'),
])
def test_distinct_comma_grouped_numbers_remain_distinct(a,b):
    assert _norm_pdf(a)!=_norm_pdf(b)
