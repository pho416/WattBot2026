"""Focused unit tests for Stage 17 Answer Contract V2, multimodal RAFR/GAVE integration, and unified pipeline."""
from __future__ import annotations

import csv
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from repro.stage17.answer_contract_v2 import (
    CONTRACT_MARKER,
    AnswerContractV2Config,
    apply_answer_contract_v2,
)
from repro.stage17.submit_pipeline import (
    SUBMISSION_COLUMNS,
    SubmissionPipelineConfig,
    apply_unified_post_retrieval,
    export_submission_csv,
    load_metadata_index,
    load_planner_cache,
    load_validated_checkpoint,
    validate_and_ground_citations,
)
from wattbot.common import digest

S17_DIR = ROOT / "outputs/research/stage17_finalization/stage17_20261126"


def _sample_body() -> dict:
    return {
        "messages": [
            {"role": "system", "content": "SYS"},
            {
                "role": "user",
                "content": (
                    "Question: What scope?\n\nContext:\n"
                    "[ref_id=docA] Scope 2 is off-site electricity.\n---\n"
                    "[ref_id=docA] Scope 2 is off-site electricity.\n\n"
                    f"{CONTRACT_MARKER}\n- explanation\n- answer\n- answer_value\n- ref_id\n\nJSON Answer:"
                ),
            },
        ]
    }


def test_answer_contract_v2_independent_toggles_and_no_op_identity() -> None:
    body = _sample_body()
    off_cfg = AnswerContractV2Config(
        enable_categorical_conciseness=False,
        enable_minimal_sufficient_citations=False,
        enable_source_operand_binding=False,
        enable_precision_cues=False,
    )
    out_off, m_off = apply_answer_contract_v2(body, off_cfg)
    assert m_off["applied"] is False
    assert out_off == body

    cit_only = AnswerContractV2Config(
        enable_categorical_conciseness=False,
        enable_minimal_sufficient_citations=True,
        enable_source_operand_binding=False,
        enable_precision_cues=False,
    )
    out_cit, m_cit = apply_answer_contract_v2(body, cit_only)
    assert m_cit["applied"] is True
    assert m_cit["active_clauses"] == 1
    assert "Minimal sufficient citations" in out_cit["messages"][1]["content"]
    assert "Categorical conciseness" not in out_cit["messages"][1]["content"]
    assert CONTRACT_MARKER in out_cit["messages"][1]["content"]


def test_unified_post_retrieval_dedup_and_contract_toggle_isolation() -> None:
    body = _sample_body()
    cfg_a = SubmissionPipelineConfig(use_dense_dedup=True, enable_rafr_visual=False, enable_contract_v2=False)
    cfg_b = SubmissionPipelineConfig(use_dense_dedup=True, enable_rafr_visual=False, enable_contract_v2=True)
    req_a, rcpt_a = apply_unified_post_retrieval(body, node_ids=[], question="Q", answer_unit="is_blank", cfg=cfg_a)
    req_b, rcpt_b = apply_unified_post_retrieval(body, node_ids=[], question="Q", answer_unit="is_blank", cfg=cfg_b)
    assert rcpt_a["dense_dedup"]["removed_exact_dups"] == 1
    assert rcpt_a["contract_v2"]["applied"] is False
    assert rcpt_b["contract_v2"]["applied"] is True
    assert digest(req_a) != digest(req_b)
    assert req_b["reasoning"] == {"effort": "medium"}
    assert req_b["max_tokens"] == 8192


def test_export_submission_csv_matches_official_schema_and_na_blanking(tmp_path: Path) -> None:
    ckpt = tmp_path / "ckpt.jsonl"
    ckpt.write_text(
        "\n".join([
            json.dumps({
                "question_id": "q1",
                "receipt": {"visible_ref_ids": ["luccioni2025c", "shen2024"]},
                "prediction": {"answer": "42", "answer_value": "42", "ref_id": "['luccioni2025c', 'hallucinated9999']", "explanation": "ok"},
            }),
            json.dumps({
                "question_id": "q2",
                "receipt": {"visible_ref_ids": ["luccioni2025c"]},
                "prediction": {"answer": "NA", "answer_value": "is_blank", "ref_id": "['luccioni2025c']", "explanation": "missing"},
            }),
        ]) + "\n",
        encoding="utf-8",
    )
    qrows = [
        {"id": "q1", "question": "Q1?", "answer_unit": "MW"},
        {"id": "q2", "question": "Q2?", "answer_unit": "is_blank"},
    ]
    out_csv = tmp_path / "sub.csv"
    n = export_submission_csv(ckpt, qrows, out_csv)
    assert n == 2
    with out_csv.open(encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    assert list(rows[0].keys()) == SUBMISSION_COLUMNS
    assert rows[0]["answer_value"] == "42"
    # Hallucinated ref_id dropped; valid ref_id grounded with real metadata.csv URL and title
    assert rows[0]["ref_id"] == "['luccioni2025c']"
    assert "arxiv.org" in rows[0]["ref_url"]
    assert rows[0]["supporting_materials"] != "provided"
    assert "luccioni2025c" in rows[0]["supporting_materials"]
    # NA abstention must blank answer, answer_value, ref_id, ref_url, supporting_materials
    assert rows[1]["answer_value"] == "is_blank"
    assert rows[1]["ref_id"] == "is_blank"
    assert rows[1]["ref_url"] == "is_blank"
    assert rows[1]["supporting_materials"] == "is_blank"


def test_citation_validation_drops_out_of_context_and_unknown_refs() -> None:
    meta = load_metadata_index()
    assert len(meta) == 122
    assert "shen2024" in meta and "luccioni2025c" in meta
    pred = {
        "answer": "13.02 days",
        "answer_value": "13.02",
        "ref_id": "['shen2024', 'luccioni2025c', 'not_a_real_paper']",
        "explanation": "computed",
    }
    grounded, audit = validate_and_ground_citations(
        pred,
        visible_refs={"shen2024"},
        metadata_index=meta,
    )
    assert grounded["ref_id"] == "['shen2024']"
    assert audit["dropped_unknown"] == ["not_a_real_paper"]
    assert audit["dropped_out_of_context"] == ["luccioni2025c"]
    assert meta["shen2024"]["url"] in grounded["ref_url"]


def test_planner_cache_loader_supports_json_and_jsonl(tmp_path: Path) -> None:
    from repro.stage16.run_controlled_eval import N20_DIR, S13_DIR

    j1 = tmp_path / "manifest.json"
    j1.write_text(json.dumps({"items": [{"question_id": "q001", "planner_queries": ["a", "b"]}]}), encoding="utf-8")
    j2 = tmp_path / "cache.jsonl"
    j2.write_text(json.dumps({"question_id": "q002", "planner_queries": ["c", "d", "e"]}) + "\n", encoding="utf-8")
    loaded = load_planner_cache([j1, j2])
    assert loaded == {"q001": ["a", "b"], "q002": ["c", "d", "e"]}

    # Also verify real frozen Stage 13 EVAL_MANIFEST.json + Native20c PLANNER_FREEZE.json load cleanly (77 unique Qs)
    real_loaded = load_planner_cache([S13_DIR / "EVAL_MANIFEST.json", N20_DIR / "PLANNER_FREEZE.json"])
    assert len(real_loaded) == 77
    assert len(real_loaded["q222"]) == 3
    assert len(real_loaded["q565"]) == 3


def test_checkpoint_resume_rejects_dry_run_contamination_and_config_mismatch(tmp_path: Path) -> None:
    import pytest

    cfg_a = SubmissionPipelineConfig(enable_rafr_visual=True, enable_vl_reranker=True, enable_contract_v2=True)
    cfg_b = SubmissionPipelineConfig(enable_rafr_visual=True, enable_vl_reranker=False, enable_contract_v2=True)
    assert cfg_a.config_sha256() != cfg_b.config_sha256()

    ckpt = tmp_path / "checkpoint_test.jsonl"
    valid_sha = "a" * 64
    ckpt.write_text(
        json.dumps({
            "question_id": "q511",
            "dry_run": True,
            "config_sha256": cfg_a.config_sha256(),
            "request_sha256": valid_sha,
            "receipt": {"final_request_sha256": valid_sha},
        }) + "\n",
        encoding="utf-8",
    )
    # Valid dry-run resume succeeds
    loaded = load_validated_checkpoint(ckpt, expected_config_sha256=cfg_a.config_sha256(), expected_dry_run=True)
    assert "q511" in loaded

    from repro.stage17.submit_pipeline import verify_checkpoint_request_identity

    assert verify_checkpoint_request_identity(
        loaded["q511"],
        actual_request_sha256=valid_sha,
        expected_config_sha256=cfg_a.config_sha256(),
        expected_dry_run=True,
    )
    with pytest.raises(RuntimeError, match="request identity mismatch"):
        verify_checkpoint_request_identity(
            loaded["q511"],
            actual_request_sha256="b" * 64,
            expected_config_sha256=cfg_a.config_sha256(),
            expected_dry_run=True,
        )

    # Dry-run record MUST be rejected under live paid mode
    with pytest.raises(RuntimeError, match="contamination"):
        load_validated_checkpoint(ckpt, expected_config_sha256=cfg_a.config_sha256(), expected_dry_run=False)

    # Config mismatch MUST be rejected
    with pytest.raises(RuntimeError, match="config mismatch"):
        load_validated_checkpoint(ckpt, expected_config_sha256=cfg_b.config_sha256(), expected_dry_run=True)


def test_live_visual_cache_keys_cover_all_dependencies() -> None:
    from repro.stage17.live_visual_runtime import (
        compute_v6_receipt_cache_key,
        compute_vl_reranker_cache_key,
    )

    base_cands = [{"figure_id": "d::p1::f1", "image_sha256": "img1", "caption": "cap1", "source_context": "ctx1"}]
    k0 = compute_vl_reranker_cache_key(question="Q?", requirement="R", rendered_cands=base_cands, revision="rev1", dpi=144, max_pixels=393216, impl_sha256="impl1")
    assert k0 != compute_vl_reranker_cache_key(question="Q?", requirement="R", rendered_cands=base_cands, revision="rev2", dpi=144, max_pixels=393216, impl_sha256="impl1")
    assert k0 != compute_vl_reranker_cache_key(question="Q?", requirement="R", rendered_cands=base_cands, revision="rev1", dpi=200, max_pixels=393216, impl_sha256="impl1")
    assert k0 != compute_vl_reranker_cache_key(question="Q?", requirement="R", rendered_cands=base_cands, revision="rev1", dpi=144, max_pixels=393216, impl_sha256="impl2")

    src = {"document_id": "d", "page": 1, "figure": "Fig. 1", "source_sha256": "s1", "region": [0, 0, 10, 10]}
    v0 = compute_v6_receipt_cache_key(
        image_sha256="img1", question="Q?", requirement="R", source=src,
        model_revision="m1", prompt_template_sha256="p1", dpi=144, max_pixels=524288,
        max_new_tokens=512, ocr_sha256="o1", detector_sha256="d1", bar_detector_sha256="b1", impl_sha256="i1",
    )
    for overrides in (
        {"model_revision": "m2"},
        {"prompt_template_sha256": "p2"},
        {"max_pixels": 262144},
        {"ocr_sha256": "o2"},
        {"detector_sha256": "d2"},
        {"bar_detector_sha256": "b2"},
        {"impl_sha256": "i2"},
    ):
        kw = dict(
            image_sha256="img1", question="Q?", requirement="R", source=src,
            model_revision="m1", prompt_template_sha256="p1", dpi=144, max_pixels=524288,
            max_new_tokens=512, ocr_sha256="o1", detector_sha256="d1", bar_detector_sha256="b1", impl_sha256="i1",
        )
        kw.update(overrides)
        assert v0 != compute_v6_receipt_cache_key(**kw)


def test_rafr_admission_rejects_entity_disjoint_q576_and_preserves_complementary_evidence() -> None:
    from repro.stage14_rafr.rafr_adapter import evaluate_evidence_admission
    from repro.stage14_rafr.rafr_ranker import extract_question_requirements

    # 1. Numeric prose idiom "per-search figure" must NOT trigger explicit visual_cues
    q576 = (
        "A popular claim puts an AI chat query at ten times the energy of a conventional search, "
        "and a 2024 academic estimate puts AI-generated search answers at 60 to 70 times. "
        "A 2025 benchmark measured a short GPT-4o query at 0.42 Wh, and the per-search figure "
        "the popular claim rests on is 0.3 Wh. True or False: that measured pair supports the 60-70x estimate."
    )
    req576 = extract_question_requirements(q576, "is_blank")
    assert "figure" not in req576.visual_cues

    # 2. Even if pronk2025::p5::fig4 is evaluated directly at Layer 2, entity-scope disjointness must reject it
    cand_pronk = {
        "figure_id": "pronk2025::p5::fig4",
        "caption": "Fig. 4. Inference energy costs per 100 requests on different 3B parameter models.",
        "section_title": "Experiments",
        "compatibility": {"contradictions": []},
    }
    ev_pronk = {
        "chart_type": "bar",
        "observations": [
            {"series": "mean", "x": "pythia-2.8B", "value": "55", "unit": "J", "confidence": "high"},
            {"series": "mean", "x": "bloom-3b", "value": "57", "unit": "J", "confidence": "high"},
        ],
        "relations": ["All models show GPU consumption per request in the range of 55-58 J"],
        "conflicts": [],
    }
    adm_pronk = evaluate_evidence_admission(cand_pronk, ev_pronk, req576)
    assert adm_pronk["admitted"] is False
    assert any("entity_scope_disjoint" in c for c in adm_pronk["question_relevance"]["contradictions"])

    # 3. Complementary visual evidence with different metric terminology MUST be preserved
    req_comp = extract_question_requirements("What is the operational electricity demand of Llama-3?", "kW")
    cand_comp = {
        "figure_id": "paperX::p4::fig2",
        "caption": "Fig. 2. Measured thermal and wall-plug draw for Llama-3.",
        "section_title": "Hardware Profile",
        "compatibility": {"contradictions": []},
    }
    ev_comp = {
        "chart_type": "bar",
        "observations": [
            {"series": "Llama-3", "x": "peak", "value": "12.4", "unit": "kW", "confidence": "high"},
        ],
        "relations": ["Llama-3 draws 12.4 kW at peak."],
        "conflicts": [],
    }
    adm_comp = evaluate_evidence_admission(cand_comp, ev_comp, req_comp)
    assert adm_comp["admitted"] is True


def test_selected_a1_e0_perception_defaults_and_cache_key() -> None:
    from repro.stage17.live_visual_runtime import compute_a1_e0_receipt_cache_key

    cfg = SubmissionPipelineConfig()
    assert cfg.visual_perception == "a1_e0"
    assert cfg.vl_min_prob == 0.0
    assert cfg.enable_contract_v2 is False
    assert cfg.deterministic_v2 is True

    src = {"document_id": "d", "page": 1, "figure": "Fig. 1", "source_sha256": "s1", "region": [0, 0, 10, 10]}
    k0 = compute_a1_e0_receipt_cache_key(
        image_sha256="img1", question="Q?", source=src, model_revision="m1",
        prompt_template_sha256="p1", dpi=144, max_pixels=2097152, max_new_tokens=1800, impl_sha256="i1",
    )
    assert k0 != compute_a1_e0_receipt_cache_key(
        image_sha256="img1", question="Q2?", source=src, model_revision="m1",
        prompt_template_sha256="p1", dpi=144, max_pixels=2097152, max_new_tokens=1800, impl_sha256="i1",
    )
    assert k0 != compute_a1_e0_receipt_cache_key(
        image_sha256="img1", question="Q?", source=src, model_revision="m2",
        prompt_template_sha256="p1", dpi=144, max_pixels=2097152, max_new_tokens=1800, impl_sha256="i1",
    )


def test_stage17_manifests_and_nonvisual_fallback_integrity() -> None:
    vis = json.loads((S17_DIR / "STAGE17_VISUAL_COMPARISON_MANIFEST.json").read_text(encoding="utf-8"))
    dev = json.loads((S17_DIR / "STAGE17_DEV_CONTRACT_V2_MANIFEST.json").read_text(encoding="utf-8"))
    ind = json.loads((S17_DIR / "STAGE17_FRESH_IND_VAL_MANIFEST.json").read_text(encoding="utf-8"))

    assert vis["enriched_count"] >= 2
    for item in vis["items"]:
        for arm_id in ("B", "C"):
            arm = item["arms"][arm_id]
            if arm["rafr_status"] == "fallback":
                assert arm["byte_identical_to_A"] is True
    assert dev["total_questions"] == 24
    assert dev["reused_baseline_responses"] == 24
    assert ind["selected_cohort_size"] == 60
    assert len(set(ind["question_ids"])) == 60
