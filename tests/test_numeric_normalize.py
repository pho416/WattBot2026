import sys
from pathlib import Path

from wattbot.submission.numeric_normalize import normalize_value as nv

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'data' / 'raw'))
import Score as sc  # noqa: E402  (official scorer, unmodified)


def _ok(gold, sub, unit):
    return bool(sc.row_bits({'answer_value': gold, 'answer_unit': unit, 'ref_id': "['x']"}, {'answer_value': sub, 'answer_unit': unit, 'ref_id': "['x']"})['val'])


def test_thousands_separator_and_operator_kept():
    assert nv('1,247.61', 'tCO2e') == ('1247.61', 'thousands_separator')
    assert nv('47,400', 'metric tons') == ('47400', 'thousands_separator')
    assert nv('>10,000', 'round trips') == ('>10000', 'thousands_separator')
    assert nv('-1,000', 'MWh')[0] == '-1000'


def test_suffix_only_for_plain_count_units():
    assert nv('8B', 'parameters') == ('8000000000', 'magnitude_suffix')
    assert nv('101B', 'parameters') == ('101000000000', 'magnitude_suffix')
    assert nv('1.5 million', 'users')[0] == '1500000'
    for unit in ('GB', 'bytes', 'MWh', 'USD', 'percent', 'million parameters', 'W'):
        assert nv('8B', unit)[1] is None and nv('8M', unit)[1] is None


def test_untouched_cases():
    for v, u in (('[5400000,5439000]', 'tCO2e'), ('[1,200,1,500]', 'kWh'), ('0.0003', 'kWh'), ('is_blank', 'kWh'), ('>600', 'Watts'), ('12.5', 'MWh'), ('abc', 'kWh')):
        assert nv(v, u)[1] is None and nv(v, u)[0] == v
    assert nv('1,000', 'is_blank')[1] is None and nv('1,000', 'kWh', 'True or False: x')[1] is None


def test_official_scorer_accepts_the_normalized_forms():
    for gold, raw, unit in (('1247.61', '1,247.61', 'tCO2e'), ('47400', '47,400', 'metric tons'), ('8000000000', '8B', 'parameters'),
                            ('101000000000', '101B', 'parameters'), ('6100000000', '6.1B', 'parameters')):
        assert not _ok(gold, raw, unit) and _ok(gold, nv(raw, unit)[0], unit)
    assert _ok('10000', nv('>10,000', 'round trips')[0], 'round trips') == _ok('10000', '>10000', 'round trips')
