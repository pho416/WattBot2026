"""Rebuild the submitted CSV from the frozen predictions (offline, no competition data) and compare byte for byte."""
from wattbot.submission.finalize import FINAL_SHA256, rebuild, strip_comparator


def test_rebuild_reproduces_the_submitted_csv(tmp_path):
    report = rebuild(tmp_path)
    assert report['raw_matches_frozen'] and report['normalized_matches_frozen'] and report['final_matches_frozen']
    assert report['final_sha256'] == FINAL_SHA256 and report['ok']
    assert [c['id'] for c in report['comparator_changes']] == ['q077', 'q495']


def test_comparator_rule_only_applies_to_measurement_units():
    assert strip_comparator('>10,000', 'round trips') == '10000'
    assert strip_comparator('>10', 'is_blank') is None
    assert strip_comparator('about 10', 'kWh') is None
