"""Test D: characterization tests for confirmed evaluator behaviours (audit only; evaluator unchanged).

Run from repo root:
  PYTHONPATH=.:outputs/research/stage14_raster_visual_understanding/validity_audit_20261125/scripts \
    .venv/bin/python -m pytest -q -p no:cacheprovider outputs/research/stage14_raster_visual_understanding/validity_audit_20261125/tests
"""
import json

import pytest

import rescore as R
from repro.stage14 import evaluate as E

RUN = E.DEFAULT_RUN
R2_POLICY = E.read(RUN / "R2_EVALUATION_PROTOCOL.json")
R2_EOS = {151645, 151643}


def saved(arm_file, fid, task="evidence"):
    return [r for r in E.records(RUN / arm_file) if r["figure_id"] == fid and r["task"] == task][-1]


# F1: invalid-JSON numerals discard an otherwise complete extraction
def test_unquoted_power_literal_discards_whole_output():
    text = '{"status": "extracted", "chart_type": "line", "series": [{"name": "a", "points": [[10^2, 0.05]]}]}'
    assert E.answer(text) == {}
    fixed, steps = R.repair(text)
    assert steps == ["power_literal"] and fixed["series"][0]["points"] == [[100.0, 0.05]]


def test_saved_chartverse_p01_is_unparseable_but_repairable():
    rec = saved("R2_CHARTVERSE_RAW_PREDICTIONS.jsonl", "P01")
    assert E.generation_status(rec, R2_POLICY["evidence"], R2_EOS) == "unparseable"
    fixed, _ = R.repair(rec["output_text"])
    assert [s["name"] for s in fixed["series"]] == ["Mean carbon intensity change", "Coal share change [p.p.]"]


# F2: bare category tokens (7B) and a complete JSON object before a later </think>
def test_saved_chartverse_p10_complete_json_is_discarded():
    rec = saved("R2_CHARTVERSE_RAW_PREDICTIONS.jsonl", "P10")
    assert E.generation_status(rec, R2_POLICY["evidence"], R2_EOS) == "truncated"
    assert E.answer(rec["output_text"]) == {}  # answer() reads only after the last </think>
    before = rec["output_text"].split("</think>", 1)[0]
    fixed, steps = R.repair(before)
    assert "quote_bare_tokens" in steps
    v100 = next(s for s in fixed["series"] if s["name"] == "V100")
    assert v100["points"] == [["7B", 220], ["13B", 370], ["65B", 480]]
    scores, _ = E.numeric("P10", [E.obj(s) for s in fixed["series"]], False)
    assert scores["correct"] == 6  # all six reference values within the unchanged 5% tolerance


# F3: categorical series encoded as tick indices are never aligned
def test_tick_index_categories_unaligned_then_resolved():
    rec = saved("R2_CHARTVERSE_RAW_PREDICTIONS.jsonl", "P07")
    result = E.answer(rec["output_text"])
    series = [E.obj(s) for s in result["series"]]
    assert E.numeric("P07", series, False)[0].get("correct", 0) == 0
    resolved, changed = R.resolve_ticks("P07", result, series)
    assert changed and E.numeric("P07", resolved, False)[0]["correct"] == 2


# F4: single-series positional credit exists for table arms only
def test_positional_binding_is_table_only():
    series = [{"name": "passes", "points": [[1.0, 25], [6.9, 165]]}]
    assert E.numeric("P04", series, table=True)[0]["correct"] == 2
    assert E.numeric("P04", series, table=False)[0].get("correct", 0) == 0


# F5: a step drawn with a duplicated x is dropped entirely by alignment
def test_duplicate_x_vertices_are_ignored():
    pred = [(7, 30.0), (7, 42.0), (15, 42.0)]
    aligned = E.align("P08", [(15, 41.7)], pred)
    assert aligned == {0: 2}
    assert E.align("P08", [(7, 30.0)], pred) == {}


# F6: no unit normalisation of x (raw parameter counts vs billions)
def test_scientific_x_units_are_not_normalised():
    series = [{"name": "100", "points": [["1e9", 25], ["2.7e9", 56]]}]
    assert E.numeric("P04", series, True)[0].get("correct", 0) == 0


# Guard: fully degenerate token streams stay unscorable under every repair
def test_nan_degenerate_output_not_repairable():
    rec = saved("R2_CHARTVERSE_RAW_PREDICTIONS.jsonl", "P03")
    assert set(rec["output_token_ids"]) == {0}
    assert R.repair(rec["output_text"])[0] == {}


# Guard: D0 reproduction of the published totals
@pytest.mark.parametrize("arm,total", [("R0", 21), ("R1", 57), ("R2", 8), ("R3", 2)])
def test_strict_totals_reproduce(arm, total):
    summary = json.loads((R.AUDIT / "experiments/RESCORE_SUMMARY.json").read_text())
    assert summary["variants"][arm]["D0_strict"]["correct"] == total
