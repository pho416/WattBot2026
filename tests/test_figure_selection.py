"""Stage 10B.2 follow-up: source-grounded figure selection (no numeric proximity)."""
from dataclasses import replace
import hashlib
import json
from pathlib import Path
import random
import sys

import fitz
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_figure_vector_extractor import CONTRACT, MARKER, native_body  # noqa: E402

from wattbot.visual import figure_evidence as fe
from wattbot.evidence import c2_requests as c2
from wattbot.contracts import ContractError
from wattbot.visual.vector_figures import extract_bar_charts, figure_regions

ROOT = Path(__file__).resolve().parents[1]
SHA = "a" * 64


def rec(label, caption, axis, unit="seconds", panel="ModelX", components=("Forward", "Backward"),
        categories=("Sparse(bsz=1)", "Dense(bsz=1)"), doc="paper", page=3):
    rows = tuple((c, None, 2.0 + i, 0.02, tuple((p, 1.0, 0.04) for p in components)) for i, c in enumerate(categories))
    return fe.FigureEvidenceRecord(document_id=doc, source_sha256=SHA, physical_page=page, figure_label=label,
                                   caption=caption, panel_title=panel, y_axis_title=axis, unit=unit, rows=rows,
                                   geometry_sha256=hashlib.sha256(f"{label}{panel}".encode()).hexdigest(),
                                   extractor_sha256="e" * 64)


STAGES = rec("Fig. 4", "Fig. 4. Training latency breakdown by stage.", "Latency (seconds)")
LAYERS = rec("Fig. 5", "Fig. 5. Training latency breakdown in terms of model layers.", "Latency (seconds)",
             components=("Attention", "MoE"))
INFER = rec("Fig. 7", "Fig. 7. Inference throughput.", "Throughput (queries/sec)", unit="queries/sec",
            components=("Prefill", "Decode"))


def test_same_model_and_category_different_quantities():
    chosen, audit = fe.select_record("What is the sparse ModelX throughput in queries/sec?", "queries/sec",
                                     [STAGES, LAYERS, INFER])
    assert chosen is INFER and audit["decision"] == "SELECTED"
    chosen, audit = fe.select_record("What is the sparse ModelX MoE layer latency?", "s", [STAGES, LAYERS, INFER])
    assert chosen is LAYERS
    assert {e["reason"] for e in audit["excluded"]} == {"unit_conflict"}


def test_explicit_figure_number_selects():
    q = "According to Figure 4, what is the sparse ModelX latency?"
    chosen, audit = fe.select_record(q, "seconds", [STAGES, LAYERS])
    assert chosen is STAGES and audit["explicit_figure_references"] == ["4"]
    assert any(e["reason"] == "explicit_figure_reference_conflict" for e in audit["excluded"])


def test_caption_scope_disambiguates():
    q = "What is the sparse ModelX training latency per model layer?"
    assert fe.select_record(q, "seconds", [STAGES, LAYERS])[0] is LAYERS
    q = "What is the sparse ModelX training latency for the backward stage?"
    assert fe.select_record(q, "seconds", [STAGES, LAYERS])[0] is STAGES


def test_contradictory_units_and_safe_unit_synonyms():
    ms = replace(STAGES, unit="ms", geometry_sha256="1" * 64)
    chosen, audit = fe.select_record("What is the sparse ModelX training latency per stage?", "s", [ms, STAGES])
    assert chosen is STAGES
    assert [e["reason"] for e in audit["excluded"]] == ["unit_conflict"]
    assert fe.canonical_unit("μs") == fe.canonical_unit("us") == "microseconds"
    assert fe.select_record("What is the sparse ModelX training latency?", "kWh", [STAGES])[0] is None


def test_unresolved_tie_abstains():
    q = "What is the total latency of the sparse ModelX?"  # names neither stages nor layers
    chosen, audit = fe.select_record(q, "seconds", [STAGES, LAYERS])
    assert chosen is None and audit["reason"] == fe.AMBIGUOUS
    other_model = replace(LAYERS, panel_title="ModelY", geometry_sha256="2" * 64)
    chosen, audit = fe.select_record(q, "seconds", [STAGES, other_model])
    assert chosen is STAGES  # the other panel names a model the question does not


def test_selection_is_deterministic_and_order_independent():
    q = "What is the sparse ModelX MoE layer latency?"
    pool = [STAGES, LAYERS, INFER]
    first = fe.select_record(q, "seconds", pool)
    for seed in range(5):
        shuffled = pool[:]
        random.Random(seed).shuffle(shuffled)
        assert fe.select_record(q, "seconds", shuffled) == first


def test_selected_record_preserves_final_request_and_hash():
    body = native_body("paper")
    chosen, _ = fe.select_record("What is the sparse ModelX MoE layer latency?", "seconds", [STAGES, LAYERS])
    out, receipt = fe.insert_figure_evidence(body, chosen, manifest_sha256=SHA, title="Paper", task_contract=CONTRACT)
    head, tail = body["messages"][1]["content"].split(MARKER, 1)
    assert out["messages"][1]["content"] == head + "\n\n" + fe.render_record(chosen, "Paper") + MARKER + tail
    assert out["messages"][0] == body["messages"][0]
    assert receipt["final"]["wire_bytes"] == len(c2.wire_bytes(out)) <= c2.MAX_REQUEST_BYTES
    with pytest.raises(ContractError, match="manifest"):
        fe.insert_figure_evidence(body, chosen, manifest_sha256="0" * 64, task_contract=CONTRACT)


XIA = ROOT / "data/papers/xia2024.pdf"
Q565 = ("What is the total execution time, in seconds, of a sparse Mixtral model with a batch size of 1 "
        "fine-tuned with a NVIDIA A40-48 GB GPU?")


def xia_records(*labels):
    manifest = json.loads((ROOT / "data/processed/parse_manifest.json").read_text(encoding="utf-8-sig"))
    source = next(d for d in manifest["documents"] if d["doc_id"] == "xia2024")["source_sha256"]
    out = []
    for page_no, label in labels:
        region = next(r["region"] for r in figure_regions(fitz.open(XIA)[page_no - 1]) if r["label"] == label)
        out += fe.records_from_extraction("xia2024", extract_bar_charts(XIA, source, page_no, region))
    return out


@pytest.mark.skipif(not XIA.is_file(), reason="corpus PDF not present")
def test_q565_question_and_source_evidence_only():
    records = xia_records((4, "Fig. 4"), (5, "Fig. 5"))
    chosen, audit = fe.select_record(Q565, "seconds", records)
    assert chosen is None and audit["reason"] == fe.AMBIGUOUS
    assert sorted((c["figure"], c["panel"]) for c in audit["candidates"]) == [("Fig. 4", "Mixtral"),
                                                                            ("Fig. 5", "Mixtral")]
    assert fe.select_record(Q565, "seconds", records) == (chosen, audit)
    # Same source evidence; an explicit figure reference or a layer-level scope term resolves it.
    explicit, _ = fe.select_record("In Fig. 5, " + Q565, "seconds", records)
    assert (explicit.figure_label, explicit.panel_title) == ("Fig. 5", "Mixtral")
    stage, _ = fe.select_record(Q565.replace("total execution time", "total forward and backward execution time"),
                                "seconds", records)
    assert (stage.figure_label, stage.panel_title) == ("Fig. 4", "Mixtral")


@pytest.mark.skipif(not XIA.is_file(), reason="corpus PDF not present")
def test_fig5_only_pool_still_selects_mixtral_panel():
    records = xia_records((5, "Fig. 5"))
    chosen, _ = fe.select_record(Q565, "seconds", records)
    assert (chosen.figure_label, chosen.panel_title) == ("Fig. 5", "Mixtral")
    row = next(r for r in chosen.rows if r[0] == "Sparse(bsz=1)")
    assert abs(row[2] - 1.97018) <= row[3]  # author value applied after extraction only
