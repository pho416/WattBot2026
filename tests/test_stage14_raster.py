from repro.stage14.evaluate import align, answer, bind, classify, numeric, number, table_series


def test_numeric_alignment_never_reuses_or_accepts_arbitrarily_distant_x():
    reference = [(45, 27.28), (61, 27.75), (125, 28.52), (211, 28.79)]
    assert align("q511", reference, [(50, 27.28), (2000, 28.79)]) == {0: 0}
    assert align("q511", reference, [(45, 27.28), (45, 27.4)]) == {}


def test_strict_multi_series_binding_and_exact_label_preservation():
    assert bind("Evolved Transformer", [{"name": "Transformer"}]) is None
    table = "Model | Measured System Power (W) | Peak Chip Power (TDP)\nGPT-3 | 330 | 330"
    scores, details = numeric("P03", table_series(table), table=True)
    assert scores["exact_correct"] == 1
    assert scores["wrong_y"] == 1
    assert scores["missing"] == 8
    assert len(details["points"]) == 10


def test_numeric_parser_distinguishes_labels_from_values():
    assert number("2.75e2") == 275
    assert number("−54.1") == -54.1
    assert number("GPT-3") is None
    assert number("2e5 text") is None


def test_explicit_rejection_distinguishes_missing_and_unsupported():
    label = {"class": "chart_unsupported", "chart_type": "box_strip"}
    result = answer('Reasoning... </think>\n```json\n{"is_chart":true,"chart_type":"box"}\n```')
    assert classify(label, result)["predicted"] == "chart_unsupported"
    assert classify(label, {})["predicted"] == "unparsed"
    assert classify(label, {"is_chart": False})["predicted"] == "non_chart"


def test_structured_evidence_can_be_scored_when_status_is_omitted():
    from repro.stage14.evaluate import model_color

    payload = '{"chart_type":"line", "axes": {}, "series": []}'
    assert answer(payload)["chart_type"] == "line"
    assert answer('{"chart_type":"line", "axes": {') == {}
    assert model_color("#4682B4") == "blue"
    assert model_color("#8B0000") == "red"


def test_oom_recovery_leaves_small_inputs_and_bounds_large_inputs():
    from repro.stage14.run import image_size_under_limit

    assert image_size_under_limit(661, 556, 2097152) == (661, 556)
    w, h = image_size_under_limit(6400, 4288, 2097152)
    assert w * h <= 2097152
    assert abs(w / h - 6400 / 4288) < 0.002


def test_generation_status_separates_token_limit_parse_and_runtime_failures():
    from repro.stage14.evaluate import generation_status

    protocol = {"max_new_tokens": 2}
    record = {"status": "ok", "task": "classification", "output_token_ids": [1, 2],
              "output_text": '{"is_chart": true}'}
    assert generation_status(record, protocol, {3}) == "truncated"
    assert generation_status({**record, "output_token_ids": [1, 3]}, protocol, {3}) == "parsed"
    assert generation_status({**record, "output_token_ids": [3], "output_text": '{"is_chart": 1}'},
                             protocol, {3}) == "unparseable"
    assert generation_status({**record, "status": "failed"}, protocol, {3}) == "runtime_failure"


def test_numeric_rates_do_not_count_unannotated_values_as_errors():
    from repro.stage14.evaluate import numeric_rates

    scores = {"correct": 2, "wrong_y": 1, "unverified_extra_points": 5, "points_total": 10}
    rates = numeric_rates(scores)
    assert rates["point_recall"] == 2 / 10
    assert rates["precision_on_aligned_predictions"] == 2 / 3
    assert rates["reference_confirmed_fraction_of_emitted"] == 2 / 8
    assert rates["unverified_extra_points"] == 5
    assert numeric_rates({})["precision_on_aligned_predictions"] is None


def test_repetition_counts_contiguous_tokens_separately_from_completion():
    from repro.stage14.evaluate import longest_identical_token_run

    assert longest_identical_token_run([]) == 0
    assert longest_identical_token_run([0, 0, 4, 0, 0, 0, 5]) == 3
    assert longest_identical_token_run([0] * 192) == 192
