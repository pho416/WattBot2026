"""Score independent arms against the frozen Stage 13 references."""
from __future__ import annotations

from collections import Counter
from colorsys import rgb_to_hsv
import csv
from functools import lru_cache
from itertools import combinations, groupby
import json
from math import ceil, isfinite, log10
import re
from statistics import median

from repro.stage13.raster_eval import NUM, SPEC, norm, parse_deplot
from repro.stage13.vlm_eval import REF_B, REF_C, colour_of
from repro.stage14.inputs import DEFAULT_RUN, RAW_FILES, STAGE13, read, sha, write

ALIASES = {
    "Coal share change": ("Coal share change p.p.",),
    "Mean carbon intensity change": ("Mean carbon intensity change %",),
    "Measured System Power": ("Measured System Power (Watts)", "Measured System Power (W)"),
    "Peak Chip Power": ("Peak Chip Power (TDP in Watts)", "Peak Chip Power (Watts)", "Peak Chip Power (TDP)"),
    "100": ("100 passes",),
    "water flow": ("Water Flow (MGD)",),
    "power": ("Power (W)",),
    "mean": ("Mean GPU consumption", "GPU consumption per request (J)"),
    **{value: (f"eps={value}", f"epsilon={value}", f"ε={value}") for value in ("0.5", "2", "5", "15", "inf")},
}
ALIASES["inf"] += ("∞", "ε=∞", "infinity")
TYPES = {"box_strip": "box", "stacked_area": "area", "stacked_area+bar": "area+bar", "bar+line": "line+bar"}
SUPPORTED = {"line", "bar", "line+bar"}
KNOWN = SUPPORTED | {"area", "area+bar", "scatter", "box", "pie", "donut", "radar", "heatmap", "other"}


P03_CATEGORIES = {
    "meena tpuv3": "meena", "t5 tpuv3": "t5", "gpt 3 v100": "gpt 3",
    "gshard 600b tpuv3": "gshard 600b", "switch transformer tpuv3": "switch transformer",
}
X_TITLES = {
    "q511": ("parameter",), "P01": ("station",), "P02": ("model fraction",),
    "P04": ("param",), "P08": ("time",), "P09": ("step",), "P10": ("size",),
}
Y_UNITS = {
    "q511": ("bleu",), "P03": ("w", "watt", "watts"), "P04": ("j", "joule", "joules"),
    "P05": ("mgd",), "P07": ("j", "joule", "joules"), "P08": ("w", "watt", "watts"),
    "P10": ("w", "watt", "watts"),
}
Q511_TICKS = {"x": (50, 100, 150, 200, 250), "y": (27, 27.5, 28, 28.5, 29, 29.5)}


def records(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line] if path.exists() else []


def obj(value):
    return value if isinstance(value, dict) else {}


def items(value):
    return value if isinstance(value, list) else []


def number(value):
    s = str(value).strip().casefold().replace("−", "-").removesuffix("%")
    if NUM.fullmatch(s):
        try:
            result = float(s.replace(",", ""))
            return result if isfinite(result) else None
        except ValueError:
            pass
    return None


def answer(text):
    text = text.rsplit("</think>", 1)[-1]
    decoder = json.JSONDecoder()
    index, result = 0, {}
    while (index := text.find("{", index)) >= 0:
        try:
            candidate, end = decoder.raw_decode(text[index:])
            index += end
            keys = set(obj(candidate))
            if keys & {"is_chart", "status"} or {"chart_type", "axes", "series"} <= keys:
                result = candidate
        except json.JSONDecodeError:
            index += 1
    return result


def table_series(text):
    _, table = parse_deplot(text)
    if not table:
        return []
    # Some engines produce Markdown tables with an outer vertical bar and delimiter row.
    if all(row[0] == row[-1] == "" for row in table):
        table = [row[1:-1] for row in table]
    header_index = next((i for i, row in enumerate(table) if len(row) > 1), None)
    if header_index is None:
        return []
    header, *rows = table[header_index:]
    return [{"name": header[col], "points": [[row[0], row[col]] for row in rows
             if len(row) > col and row[0] and number(row[col]) is not None]}
            for col in range(1, len(header))]


def bind(name, series):
    simplify = lambda value: norm(str(value).replace("∞", "inf"))
    names = {simplify(value) for value in (name, *ALIASES.get(name, ()))}
    found = [i for i, item in enumerate(series) if simplify(item.get("name")) in names]
    return found[0] if len(found) == 1 else None


def points(series):
    return [(pair[0], number(pair[1])) for pair in items(series.get("points"))
            if isinstance(pair, list) and len(pair) == 2 and number(pair[1]) is not None]


def align(fid, refs, preds):
    if SPEC[fid].get("categorical"):
        def category(value):
            normalized = norm(value)
            return P03_CATEGORIES.get(normalized, normalized) if fid == "P03" else normalized

        groups = {norm(x): [j for j, (p, _) in enumerate(preds) if norm(x) == category(p)] for x, _ in refs}
        return {i: groups[norm(x)][0] for i, (x, _) in enumerate(refs) if len(groups[norm(x)]) == 1}

    def coord(value):
        value = number(value)
        if fid == "P01":
            return log10(value) if value is not None and value > 0 else None
        return value

    left = sorted((coord(x), i) for i, (x, _) in enumerate(refs))
    candidates = [(coord(x), i) for i, (x, _) in enumerate(preds)]
    counts = Counter(x for x, _ in candidates)
    right = sorted((x, i) for x, i in candidates if x is not None and counts[x] == 1)
    limit = 0.05 * (left[-1][0] - left[0][0]) + 1e-12

    @lru_cache(None)
    def solve(i, j):
        if i == len(left) or j == len(right):
            return 0, 0.0, ()
        distance = abs(left[i][0] - right[j][0])
        choices = [solve(i + 1, j), solve(i, j + 1)]
        if distance <= limit:
            count, error, matches = solve(i + 1, j + 1)
            choices.append((count + 1, error + distance, ((left[i][1], right[j][1]),) + matches))
        return min(choices, key=lambda option: (-option[0], option[1]))

    return dict(solve(0, 0)[2])


def derived_trend(pred, span):
    converted = [(number(x), y) for x, y in pred]
    if len(converted) < 2 or any(x is None for x, _ in converted):
        return None
    if len({x for x, _ in converted}) != len(converted):
        return None
    ys = [y for _, y in sorted(converted)]
    tolerance = 0.01 * span
    deltas = [b - a for a, b in zip(ys, ys[1:])]
    if max(ys) - min(ys) <= tolerance:
        return "flat"
    if all(delta >= -tolerance for delta in deltas):
        return "increasing"
    if all(delta <= tolerance for delta in deltas):
        return "decreasing"
    return "mixed"


def numeric(fid, series, table):
    spec = SPEC[fid]
    scores, compared, bound, used = Counter(), [], {}, set()
    for name, (_, reference) in spec["series"].items():
        index = bind(name, series)
        named = index is not None
        if not named and table and len(spec["series"]) == len(series) == 1 and fid != "P05":
            index = 0
        pred = points(series[index]) if index is not None and index not in used else []
        if index is not None:
            used.add(index)
        if named:
            bound[name] = pred
        scores["series_total"] += 1
        scores["named_series"] += named
        scores["positional_series"] += index is not None and not named
        aligned = align(fid, reference, pred)
        scores["unverified_extra_points"] += len(pred) - len(aligned)
        for i, (x, y) in enumerate(reference):
            group = "exact" if spec.get("exact") else "approx"
            tolerance = (1e-9 if group == "exact" else spec["rel_tol"] * abs(y) if spec.get("rel_tol")
                         else 0.05 * (3 if fid == "P06" and name == "Industry Average" else spec["span"]))
            found = pred[aligned[i]] if i in aligned else None
            error = abs(found[1] - y) if found is not None else None
            outcome = "missing" if error is None else "correct" if error <= tolerance else "wrong_y"
            scores["points_total"] += 1
            scores[group + "_total"] += 1
            scores[group + "_correct"] += outcome == "correct"
            scores[outcome] += 1
            compared.append({"series": name, "reference": [x, y], "prediction": found,
                             "outcome": outcome, "absolute_error": error, "y_tolerance": tolerance})
    unknown = [item for i, item in enumerate(series) if i not in used]
    scores["unbound_series"] = len(unknown)
    scores["unverified_extra_points"] += sum(len(points(item)) for item in unknown)
    trends = {}
    if not spec.get("categorical"):
        for name, pred in bound.items():
            _, ref = spec["series"][name]
            observed = derived_trend(pred, spec["span"])
            trends[name] = {"observed": observed, "x_coverage": [min(x for x, _ in ref), max(x for x, _ in ref)],
                            "aligned_reference_endpoints": all(point["prediction"] is not None for point in
                                (next(r for r in compared if r["series"] == name and r["reference"][0] == k)
                                 for k in (ref[0][0], ref[-1][0])))}
    relations = {}
    for a, b in spec.get("above", []):
        left = {str(x).casefold(): y for x, y in bound.get(a, [])}
        right = {str(x).casefold(): y for x, y in bound.get(b, [])}
        common = left.keys() & right.keys()
        relations[f"{a} above {b}"] = {"shared_x": len(common), "ordered_on_grid": sum(left[x] > right[x] for x in common)}
    return dict(scores), {"points": compared, "sampled_order": relations, "derived_trends": trends, "named_series": list(bound), "unbound_series": [s.get("name") for s in unknown]}


def model_color(value):
    text = str(value).strip()
    if re.fullmatch(r"#[0-9a-fA-F]{6}", text):
        channels = [int(text[i:i + 2], 16) / 255 for i in (1, 3, 5)]
        hue, saturation, brightness = rgb_to_hsv(*channels)
        hue *= 360
        if brightness < 0.15:
            return "black"
        if saturation < 0.15:
            return "gray"
        for limit, color in ((15, "red"), (45, "orange"), (70, "yellow"), (165, "green"),
                             (195, "cyan"), (260, "blue"), (295, "purple"), (345, "pink")):
            if hue < limit:
                return color
        return "red"
    return colour_of(text)


def semantic(fid, result, series):
    y_words, (x_log, y_log), right_exists, colors = REF_B[fid]
    trends, highest, crossing = REF_C[fid]
    axes = obj(result.get("axes"))
    x, y = obj(axes.get("x")), obj(axes.get("y"))
    score = Counter({
        "y_title_correct": any(word in norm(y.get("title")) for word in y_words),
        "x_scale_correct": x.get("scale") == ("categorical" if SPEC[fid].get("categorical") else "log" if x_log else "linear"),
        "y_scale_correct": y.get("scale") == ("log" if y_log else "linear"),
        "right_axis_correct": "right_y" in axes and bool(obj(axes["right_y"])) == right_exists,
    })
    if fid in X_TITLES:
        score["x_title_total"] += 1
        score["x_title_correct"] += any(word in norm(x.get("title")) for word in X_TITLES[fid])
    if fid in Y_UNITS:
        score["y_units_total"] += 1
        score["y_units_correct"] += str(y.get("unit", "")).casefold() in Y_UNITS[fid]
    if fid == "P05":
        score["right_units_total"] += 1
        score["right_units_correct"] += str(obj(axes.get("right_y")).get("unit", "")).casefold() == "mld"
    if fid == "q511":
        for key, ticks in Q511_TICKS.items():
            got = {number(v) for v in items(obj(axes.get(key)).get("ticks"))} - {None}
            score["tick_total"] += len(ticks)
            score["tick_correct"] += len(set(ticks) & got)
            score["extra_ticks"] += len(got - set(ticks))
    for name, color in colors.items():
        index = bind(name, series)
        if index is None and len(colors) == len(series) == 1 and name in {"water flow", "mean", "power"}:
            index = 0
        axis = "right_y" if fid == "P06" and name == "Industry Average" else "y"
        score["color_total"] += 1
        score["color_correct"] += index is not None and model_color(series[index].get("color")) == color
        score["axis_binding_total"] += 1
        score["axis_binding_correct"] += index is not None and series[index].get("axis") == axis
    for name, trend in trends.items():
        index = 0 if name == "*" and len(series) == 1 else bind(name, series)
        score["trend_total"] += 1
        score["trend_correct"] += index is not None and series[index].get("trend") == trend
    if highest and fid != "P06":  # P06 uses incomparable scales.
        score["highest_total"] += 1
        score["highest_correct"] += bind(highest, [{"name": result.get("highest_series")}]) is not None
    if crossing and fid != "P03":  # Categorical order changes do not imply a plotted intersection.
        score["crossing_total"] += 1
        score["crossing_correct"] += result.get("crossing") == crossing
    return dict(score)


def classify(label, result):
    value = result.get("is_chart")
    typ = result.get("chart_type")
    typ = TYPES.get(typ, typ) if isinstance(typ, str) else None
    truth_type = TYPES.get(label["chart_type"], label["chart_type"])
    truth = label["class"]
    predicted = ("non_chart" if value is False else "unparsed" if value is not True else
                 "chart_supported" if typ in SUPPORTED else "chart_unsupported" if typ in KNOWN else "chart_type_unparsed")
    return {"truth": truth, "predicted": predicted, "is_chart": value if isinstance(value, bool) else None,
            "predicted_type": typ, "truth_type": truth_type,
            "type_correct": value is True and typ == truth_type if truth != "non_chart" else None,
            "log_flag_correct": result.get("log_axis") is ("log_axis" in label.get("flags", []))
            if truth != "non_chart" else None,
            "dual_flag_correct": result.get("dual_y_axis") is ("dual_axis" in label.get("flags", []))
            if truth != "non_chart" else None}


def rate(n, d):
    return n / d if d else None


def longest_identical_token_run(token_ids):
    return max((sum(1 for _ in run) for _, run in groupby(token_ids)), default=0)


def generation_status(record, task_protocol, eos_ids):
    """Classify the saved completion independently of image correctness."""
    if record.get("status") != "ok":
        return "runtime_failure"
    token_ids = record.get("output_token_ids", [])
    if token_ids and len(token_ids) >= task_protocol["max_new_tokens"] and token_ids[-1] not in eos_ids:
        return "truncated"
    result = answer(record.get("output_text", ""))
    if record["task"] == "classification":
        if "is_chart" not in result or not (result["is_chart"] is None or isinstance(result["is_chart"], bool)):
            return "unparseable"
    else:
        status = result.get("status")
        if not result or status not in (None, "extracted", "unsupported", "non_chart", "uncertain"):
            return "unparseable"
        if status in (None, "extracted") and not isinstance(result.get("series"), list):
            return "unparseable"
    return "parsed"


def numeric_rates(scores):
    correct, wrong, extra = (scores.get(key, 0) for key in ("correct", "wrong_y", "unverified_extra_points"))
    emitted = correct + wrong + extra
    return {
        "point_recall": rate(correct, scores.get("points_total", 0)),
        "precision_on_aligned_predictions": rate(correct, correct + wrong),
        "reference_confirmed_fraction_of_emitted": rate(correct, emitted),
        "emitted_numeric_points": emitted,
        "aligned_numeric_points": correct + wrong,
        "wrong_aligned_points": wrong,
        "unverified_extra_points": extra,
        "wrong_aligned_fraction_of_emitted": rate(wrong, emitted),
    }


def classification_metrics(rows):
    charts = [row for row in rows if row["truth"] != "non_chart"]
    negatives = [row for row in rows if row["truth"] == "non_chart"]
    unsupported = [row for row in charts if row["truth"] == "chart_unsupported"]
    tp = sum(row["is_chart"] is True for row in charts)
    fp = sum(row["is_chart"] is True for row in negatives)
    fn = len(charts) - tp
    return {"n": len(rows), "tp": tp, "fp": fp, "fn": fn, "precision": rate(tp, tp + fp),
            "recall": rate(tp, tp + fn), "f1": rate(2 * tp, 2 * tp + fp + fn),
            "false_positive_rate": rate(fp, len(negatives)), "false_negative_rate": rate(fn, len(charts)),
            "explicit_nonchart_rejection": rate(sum(r["is_chart"] is False for r in negatives), len(negatives)),
            "unsupported_rejection": rate(sum(r["predicted"] == "chart_unsupported" for r in unsupported), len(unsupported)),
            "chart_type_accuracy": rate(sum(r["type_correct"] for r in charts), len(charts)),
            "uncertain_or_unparsed": sum(r["is_chart"] is None for r in rows),
            "log_flag_accuracy": rate(sum(r["log_flag_correct"] for r in charts), len(charts)),
            "dual_flag_accuracy": rate(sum(r["dual_flag_correct"] for r in charts), len(charts)),
            "confusion": {label: dict(Counter(r["predicted"] for r in rows if r["truth"] == label))
                          for label in ("non_chart", "chart_supported", "chart_unsupported")}}


def latency(seconds):
    if not seconds:
        return {"successful": 0, "median_seconds": None, "p95_seconds": None, "throughput_per_second": None}
    durations = sorted(seconds)
    count = len(durations)
    return {"successful": count, "median_seconds": median(durations),
            "p95_seconds": durations[ceil(0.95 * count) - 1], "throughput_per_second": rate(count, sum(durations))}


def csv_rows(path, rows):
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(dict.fromkeys(key for row in rows for key in row)))
        writer.writeheader()
        for row in rows:
            writer.writerow({key: json.dumps(val) if isinstance(val, dict) else val for key, val in row.items()})


def pairwise_numeric(details):
    result = {}
    for left, right in combinations(details, 2):
        per_image = {}
        for fid in SPEC:
            if fid == "q511" or fid not in details[left] or fid not in details[right]:
                continue
            counts = Counter()
            for a, b in zip(details[left][fid]["points"], details[right][fid]["points"], strict=True):
                if (a["series"], a["reference"]) != (b["series"], b["reference"]):
                    raise ValueError(f"Point references differ between arms on {fid}")
                first, second = a["outcome"] == "correct", b["outcome"] == "correct"
                outcome = "both" if first and second else "only_" + left if first else "only_" + right if second else "neither"
                counts[outcome] += 1
            per_image[fid] = dict(counts)
        total = Counter()
        for counts in per_image.values():
            total.update(counts)
        result[left + "_vs_" + right] = {"images": len(per_image), "points": dict(total), "per_image": per_image}
    return result


def run(out=DEFAULT_RUN):
    labels = read(STAGE13 / "RASTER_CLASSIFICATION_SET.json")["items"]
    archived = [r for r in records(STAGE13 / "RASTER_EXTRACTION_RESULTS.jsonl") if r["method"] == "deplot"]
    original = [r for r in read(STAGE13 / "RASTER_EVALUATION.json") if r["method"] == "deplot"]
    identities = {r["figure_id"]: r for r in read(out / "AUTHENTICATED_INPUTS.json")}
    recovery = out / "OOM_RECOVERY_PROTOCOL.json"
    recovery_hash = sha(recovery) if recovery.exists() else None
    arms = {"R0": archived, **{arm: records(out / filename) for arm, filename in RAW_FILES.items()}}
    per_image, comparison, aggregate, resources, details = [], [], {}, {}, {}
    for arm, raw in arms.items():
        specific = out / f"{arm}_EVALUATION_PROTOCOL.json"
        protocol_file = specific if specific.exists() else out / "EVALUATION_PROTOCOL.json"
        protocol = sha(protocol_file)
        policy = read(protocol_file)
        runtime_file = out / f"{arm}_RUNTIME.json"
        runtime = read(runtime_file) if runtime_file.exists() else None
        eos = (runtime or {}).get("generation_config", {}).get("eos_token_id")
        eos_ids = set(eos if isinstance(eos, list) else [eos])
        semantic_arm = arm in {"R1", "R2"}
        expected_keys = {(fid, task) for fid, source in identities.items()
                         for task in (("classification", "evidence") if semantic_arm else ("table",))
                         if task == "classification" or source["is_extraction_benchmark"]}
        expected = len(expected_keys)
        latest = {(r["figure_id"], r.get("task", "table")): r for r in raw}
        if set(latest) - expected_keys:
            raise ValueError(f"Unexpected request keys for {arm}: {set(latest) - expected_keys}")
        outcomes, repetition, extraction_outcomes = Counter(), Counter(), Counter()
        scored = {"diagnostic": Counter(), "independent": Counter()}
        classified, negatives, positives, details[arm] = [], [], [], {}
        for (fid, task), record in latest.items():
            if arm != "R0" and (record["image_sha256"] != identities[fid]["image_sha256"]
                                or record["configuration"]["protocol_sha256"] != protocol):
                raise ValueError(f"Raw prediction provenance mismatch: {arm} {fid} {task}")
            if record.get("recovery_protocol_sha256", recovery_hash) != recovery_hash:
                raise ValueError(f"Recovery protocol mismatch: {arm} {fid} {task}")
            row = {"arm": arm, "figure_id": fid, "task": task, "status": record.get("status", "ok"),
                   "oom_recovery": "recovery_protocol_sha256" in record,
                   "seconds": record["seconds"]}
            if semantic_arm:
                outcome = generation_status(record, policy[task], eos_ids)
                row["generation_status"] = outcome
                row["longest_identical_token_run"] = longest_identical_token_run(record.get("output_token_ids", ()))
                outcomes[task, outcome] += 1
                if row["longest_identical_token_run"] >= 16:
                    repetition[task, outcome] += 1
            per_image.append(row)
            if row["status"] != "ok":
                continue
            text = record.get("output_text", "")
            result = answer(text) if semantic_arm and outcome == "parsed" else {}
            if task == "classification":
                row.update(classify(labels[fid], result))
                classified.append(row)
                continue
            if task == "evidence":
                series = [obj(item) for item in items(result.get("series"))]
                row["extraction_status"] = result.get("status", "status_missing" if result else "unparsed")
            else:
                if arm == "R3":
                    paddle = obj(record["structured_result"])
                    text = obj(paddle.get("res", paddle)).get("result", "")
                series = table_series(text) if isinstance(text, str) else []
                row["extraction_status"] = ("numeric_table" if any(points(item) for item in series) else
                                            "table_without_numeric_rows" if series else "unparsed_table")
            extraction_outcomes[row["extraction_status"]] += 1
            if fid not in SPEC:
                row.update(truth=labels[fid]["class"], numeric_claims=sum(len(points(s)) for s in series),
                           semantic_claims=bool(series or obj(result.get("axes")) or items(result.get("relations"))))
                negatives.append(row)
                continue
            metrics, detail = numeric(fid, series, task == "table")
            if task == "evidence":
                metrics.update(semantic(fid, result, series))
                metrics["evidence_chart_type_total"] = 1
                metrics["evidence_chart_type_correct"] = classify(
                    labels[fid], {"is_chart": True, "chart_type": result.get("chart_type")}
                )["type_correct"]
                detail["direct_observations"] = result
            row.update(metrics, **numeric_rates(metrics))
            if fid != "q511":
                positives.append(row)
            scored["diagnostic" if fid == "q511" else "independent"].update(metrics)
            details[arm][fid] = detail
        timings = [r["seconds"] for r in latest.values() if r.get("status", "ok") == "ok"]
        tasks = {task for _, task in latest}
        costs = {
            "runtime": runtime,
            **latency(timings),
            "by_task": {task: latency([r["seconds"] for (_, key), r in latest.items()
                                      if key == task and r.get("status", "ok") == "ok"]) for task in sorted(tasks)},
            "failed_attempts": sum(r.get("status", "ok") != "ok" for r in raw),
            "oom_attempts": sum("out of memory" in r.get("error", "").casefold() for r in raw),
            "recovery_attempts": sum("recovery_protocol_sha256" in r for r in raw),
            "recovered_requests": sum("recovery_protocol_sha256" in r and r["status"] == "ok" for r in latest.values()),
            "archived_load_seconds": raw[0].get("model_load_seconds") if arm == "R0" else None,
            "archived_max_sampled_rss_gib": max(r["rss_gb"] for r in raw) if arm == "R0" else None,
        }
        resources[arm] = costs
        neg = {}
        for label in ("non_chart", "chart_unsupported"):
            subset = [r for r in negatives if r["truth"] == label]
            neg[label] = {"n": len(subset), "numeric_emitting": sum(r["numeric_claims"] > 0 for r in subset),
                          "emitted_numeric_claims": sum(r["numeric_claims"] for r in subset),
                          "unscorable_vlm_outputs": sum(r.get("generation_status") in {"truncated", "unparseable"} for r in subset),
                          "semantic_emitting": sum(r["semantic_claims"] for r in subset)}
            if label == "non_chart":
                neg[label]["unsupported_value_rate_among_parsed_numeric_claims"] = (
                    1.0 if neg[label]["emitted_numeric_claims"] else None)
            else:
                neg[label]["unsupported_value_rate_among_parsed_numeric_claims"] = None
        cls = classification_metrics(classified) if classified else None
        parsed_classifications = [row for row in classified if row.get("generation_status") == "parsed"]
        parsed_cls = classification_metrics(parsed_classifications) if parsed_classifications else None
        independent = dict(scored["independent"])
        aggregate[arm] = {"expected": expected, "unique_requests": len(latest), "successful": len(timings),
                          "classification": cls, "classification_parsed_only": parsed_cls,
                          "negative_controls": neg,
                          "missing_requests": sorted(expected_keys - latest.keys()),
                          "generation_outcomes": {task: {status: n for (kind, status), n in outcomes.items() if task == kind}
                                                  for task in sorted(tasks)} if semantic_arm else None,
                          "identical_token_run_at_least_16": {
                              task: {status: n for (kind, status), n in repetition.items() if task == kind}
                              for task in sorted(tasks)} if semantic_arm else None,
                          "extraction_outcomes": dict(extraction_outcomes),
                          "independent": independent, "diagnostic": dict(scored["diagnostic"]),
                          "numeric_rates_independent": numeric_rates(independent),
                          "numeric_rates_diagnostic": numeric_rates(scored["diagnostic"])}
        def count(correct, total):
            return f"{independent.get(correct, 0)}/{independent[total]}" if independent.get(total) else "N/A"

        comparison.append({
            "arm": arm, "successful_requests": len(timings), "expected_requests": expected,
            "classification_n": cls["n"] if cls else "pending" if semantic_arm else "N/A",
            **{key: cls[key] if cls else "pending" if semantic_arm else "N/A"
               for key in ("precision", "recall", "f1", "false_positive_rate", "false_negative_rate",
                           "explicit_nonchart_rejection", "unsupported_rejection", "chart_type_accuracy")},
            "independent_positive_images": len(positives),
            "evidence_chart_type": count("evidence_chart_type_correct", "evidence_chart_type_total"),
            "classification_truncated": outcomes["classification", "truncated"] if semantic_arm else "N/A",
            "evidence_truncated": outcomes["evidence", "truncated"] if semantic_arm else "N/A",
            "classification_repetition": sum(n for (task, _), n in repetition.items() if task == "classification")
            if semantic_arm else "N/A",
            "evidence_repetition": sum(n for (task, _), n in repetition.items() if task == "evidence")
            if semantic_arm else "N/A",
            "classification_unparseable": outcomes["classification", "unparseable"] if semantic_arm else "N/A",
            "evidence_unparseable": outcomes["evidence", "unparseable"] if semantic_arm else "N/A",
            "x_title": count("x_title_correct", "x_title_total"),
            "y_title": f"{independent['y_title_correct']}/{len(positives)}" if semantic_arm and positives else "N/A",
            "axis_units": count("y_units_correct", "y_units_total"),
            "legend_color_binding": count("color_correct", "color_total"),
            "series_axis_binding": count("axis_binding_correct", "axis_binding_total"),
            "named_series": count("named_series", "series_total"),
            "exact_points": count("exact_correct", "exact_total"),
            "approximate_points": count("approx_correct", "approx_total"),
            "points_within_tolerance": count("correct", "points_total"),
            "direct_trends": count("trend_correct", "trend_total"),
            "direct_highest": count("highest_correct", "highest_total"),
            "direct_crossing": count("crossing_correct", "crossing_total"),
            **numeric_rates(independent),
            "non_chart_numeric_claims": neg["non_chart"]["emitted_numeric_claims"],
            "unscorable_non_chart_extractions": neg["non_chart"]["unscorable_vlm_outputs"],
            "non_chart_numeric_emissions": f"{neg['non_chart']['numeric_emitting']}/{neg['non_chart']['n']}",
            "unsupported_numeric_emissions": f"{neg['chart_unsupported']['numeric_emitting']}/{neg['chart_unsupported']['n']}",
            "median_seconds": costs["median_seconds"],
        })
    aggregate["R0"]["archived_stage13_scores"] = original
    csv_rows(out / "PER_IMAGE_EVALUATION.csv", per_image)
    csv_rows(out / "CAPABILITY_COMPARISON.csv", comparison)
    write(out / "AGGREGATE_METRICS.json", aggregate)
    write(out / "RESOURCE_MEASUREMENTS.json", resources)
    write(out / "NUMERICAL_MATCH_DETAILS.json", details)
    write(out / "PAIRED_NUMERICAL_COMPARISON.json", {
        "interpretation": "Correctness overlap on identical independent positive references. Unique wins indicate potential yield with gold-assisted selection. This does not evaluate a fusion policy.",
        "comparisons": pairwise_numeric(details),
    })
    q511 = read(STAGE13 / "Q511_FIGURE_TRACE.json")
    write(out / "Q511_VISUAL_EVIDENCE_TRACE.json", {
        "source": identities["q511"], "reference": q511["reference_annotation_frozen_before_methods"],
        "stage13_deplot": next(r for r in original if r["figure_id"] == "q511"),
        "arms": {arm: {"scored_evidence": details[arm].get("q511"), "raw": [
            {key: value for key, value in row.items() if key in {"task", "status", "output_text", "structured_result", "error", "protocol_id", "seconds"}}
            for row in raw if row["figure_id"] == "q511"]} for arm, raw in arms.items()},
        "scope": "Observed plotted extent only",
    })


if __name__ == "__main__":
    run()
