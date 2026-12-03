"""Focused unit tests for Stage 16 fusion-preserving evidence selection and packing."""
from __future__ import annotations

from pathlib import Path
import sys
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from repro.stage16.builder_restore import verify_persistent_jina_assets
from repro.stage16.fusion_packer import (
    RankTracker,
    fusion_preserving_select_and_pack,
    is_redundant_same_doc_overlap,
    is_trivial_stub,
)


def _snip(nid: str, doc: str, text: str) -> SimpleNamespace:
    return SimpleNamespace(node_id=nid, text=text, metadata={"document_id": doc})


def _req_bytes(items) -> int:
    return sum(len(getattr(x, "text", "").encode("utf-8")) + 40 for x in items)


def test_trivial_stub_and_safe_overlap_preserves_new_numbers() -> None:
    assert is_trivial_stub("Page 57")
    assert is_trivial_stub("short")
    assert not is_trivial_stub("AWS global data center WUE improved to 0.18 L/kWh in 2023.")

    ex_norm = "aws global data center wue improved to 0.18 liters per kwh in 2023 across regions"
    ex_toks = set(ex_norm.split())
    ex_nums = {"0.18", "2023"}
    # Subsumed with NO new numbers -> redundant
    drop1, _ = is_redundant_same_doc_overlap(
        "aws global data center wue improved to 0.18 liters per kwh in 2023",
        set("aws global data center wue improved to 0.18 liters per kwh in 2023".split()),
        {"0.18", "2023"},
        [(ex_norm, ex_toks, ex_nums)],
    )
    assert drop1 is True

    # Same text overlap BUT introduces distinct number 0.19 -> MUST preserve!
    drop2, _ = is_redundant_same_doc_overlap(
        "aws global data center wue improved to 0.18 liters per kwh from 0.19 in 2022",
        set("aws global data center wue improved to 0.18 liters per kwh from 0.19 in 2022".split()),
        {"0.18", "0.19", "2022"},
        [(ex_norm, ex_toks, ex_nums)],
    )
    assert drop2 is False


def test_rank_tracker_propagates_child_ranks_to_parents() -> None:
    rt = RankTracker()
    rt.record_query_hits([
        SimpleNamespace(node=SimpleNamespace(node_id="amazon2023:sec42:p92:s1206")),
        SimpleNamespace(node=SimpleNamespace(node_id="li2025b:sec2:p4:s12")),
    ])
    rt.record_aggregated([
        SimpleNamespace(node=SimpleNamespace(node_id="amazon2023:sec42:p92:s1206")),
    ])
    agg, qmap = rt.rank_features("amazon2023:sec42:p92", fallback_rank=50)
    assert agg == 1
    assert qmap == {0: 1}


def test_rare_operand_beats_saturated_long_essay_under_tight_budget() -> None:
    # Simulate q220 geometry: 12 dense chunks from li2025b, tight budget fits only ONE of two 500B spans
    dense = [_snip(f"li2025b:s{i}", "li2025b", f"Water footprint electricity generation background chunk {i} with 3.14 L/kWh.") for i in range(12)]
    long_redundant = _snip(
        "li2025b:s99",
        "li2025b",
        "Water consumption footprint electricity generation cloud provider data center IT electricity liters kWh " * 6,
    )
    rare_operand = _snip(
        "amazon2023:sec42:p92:s1206",
        "amazon2023",
        "AWS global data center WUE is 0.18 liters of water per kWh of IT electricity in 2023." + (" " * 400),
    )
    stub = _snip("shehabi2024:p57", "shehabi2024", "Page 57")

    rt = RankTracker()
    rt.record_query_hits([rare_operand, long_redundant])
    rt.record_aggregated([rare_operand, long_redundant])

    selected, audit = fusion_preserving_select_and_pack(
        dense,
        [long_redundant, stub, rare_operand],
        ["cloud provider data center water liters per kWh IT electricity", "U.S. average water consumption per kWh"],
        request_bytes=_req_bytes,
        supplemental_byte_budget=600,
        max_supplemental_spans=16,
        rank_tracker=rt,
    )
    sel_ids = [s.node_id for s in selected]
    # Dense backbone untouched
    assert sel_ids[:12] == [d.node_id for d in dense]
    # Rare operand selected over saturated long essay; stub omitted
    assert "amazon2023:sec42:p92:s1206" in sel_ids
    assert "li2025b:s99" not in sel_ids
    assert "shehabi2024:p57" not in sel_ids
    assert audit["supplemental_request_bytes"] <= 600
    assert audit["dedup_stats"]["trivial_stub"] == 1


def test_primary_multi_span_doc_not_starved_by_low_rank_distractor() -> None:
    dense = [_snip(f"wattgpu2026:s{i}", "wattgpu2026", f"GPU power measurement benchmark chunk {i}.") for i in range(8)]
    primary_hit = _snip(
        "wattgpu2026:sec1:p1:s22",
        "wattgpu2026",
        "Deploying Llama 3.1 8B on an NVIDIA A30 can reduce power draw by 43% compared to H100.",
    )
    low_distractor = _snip(
        "other2025:sec1:p1:s5",
        "other2025",
        "General discussion of server deployment and cloud software routing.",
    )
    rt = RankTracker()
    rt.record_query_hits([primary_hit] + [_snip(f"pad:s{i}", "pad", "padding") for i in range(14)] + [low_distractor])
    rt.record_aggregated([primary_hit, low_distractor])

    selected, _ = fusion_preserving_select_and_pack(
        dense,
        [low_distractor, primary_hit],
        ["smaller older GPU 43% power reduction 8-billion-parameter model"],
        request_bytes=_req_bytes,
        supplemental_byte_budget=180,
        max_supplemental_spans=1,
        rank_tracker=rt,
    )
    assert selected[-1].node_id == "wattgpu2026:sec1:p1:s22"


def test_persistent_jina_assets_verified() -> None:
    snap, mods = verify_persistent_jina_assets(ROOT)
    assert (snap / "model.safetensors").is_file()
    assert (mods / "transformers_modules" / "jinaai").is_dir()


def test_safe_dense_dedup_preserves_distinct_sources_and_merges_provenance() -> None:
    from repro.stage16.fusion_packer_v2 import safe_dedupe_dense_snippets, safe_dedupe_serialized_body

    snips = [
        _snip("docA:s1", "docA", "Exact same text block."),
        _snip("docA:s2", "docA", "Exact  same\ntext block."),
        _snip("docB:s1", "docB", "Exact same text block."),  # different doc_id -> MUST keep!
    ]
    kept, stats = safe_dedupe_dense_snippets(snips)
    assert len(kept) == 2
    assert [k.node_id for k in kept] == ["docA:s1", "docB:s1"]
    assert kept[0].metadata["merged_node_ids"] == ["docA:s2"]
    assert stats["removed_exact_dups"] == 1

    body = {
        "messages": [
            {"role": "system", "content": "SYS"},
            {
                "role": "user",
                "content": (
                    "Question: Q\n\nContext:\n"
                    "[ref_id=docA] Block one.\n---\n"
                    "[ref_id=docA] Block one.\n---\n"
                    "[ref_id=docB] Block one.\n\n"
                    "Return STRICT JSON"
                ),
            },
        ]
    }
    dedup_body, bstats = safe_dedupe_serialized_body(body)
    assert bstats["removed_exact_dups"] == 1
    assert bstats["kept_blocks"] == 2
    assert "[ref_id=docA] Block one." in dedup_body["messages"][1]["content"]
    assert "[ref_id=docB] Block one." in dedup_body["messages"][1]["content"]


def test_packer_v2_preserves_second_same_doc_span_over_giant_off_gold_table() -> None:
    from repro.stage16.fusion_packer_v2 import fusion_preserving_select_and_pack_v2

    dense = [_snip("other:s0", "other", "Background sentence.")]
    gs_1 = _snip("greenserv2026:sec2:p2", "greenserv2026", "GreenServ dynamic routing reduces LLM inference energy. " * 20)
    gs_2 = _snip("greenserv2026:sec8:p9", "greenserv2026", "Compared to static baselines GreenServ achieves 43% energy reduction. " * 12)
    giant_off = _snip("han2024:sec22:p25", "han2024", ("On-road car emissions baseline energy reduction table " * 110))

    rt = RankTracker()
    rt.record_query_hits([gs_1, gs_2, giant_off])
    rt.record_aggregated([gs_1, gs_2, giant_off])

    selected, _ = fusion_preserving_select_and_pack_v2(
        dense,
        [gs_1, giant_off, gs_2],
        ["GreenServ dynamic routing static baseline energy reduction"],
        request_bytes=_req_bytes,
        supplemental_byte_budget=3000,
        max_supplemental_spans=16,
        rank_tracker=rt,
    )
    sel_ids = [s.node_id for s in selected]
    assert "greenserv2026:sec2:p2" in sel_ids
    assert "greenserv2026:sec8:p9" in sel_ids
    assert "han2024:sec22:p25" not in sel_ids


