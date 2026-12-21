# Module renames (2026-12-21)

The source tree was reorganized after the competition. The final pipeline moved from `wattbot/` and `repro/` into
`src/wattbot/<stage>/`, under names that say what each module does; everything else moved to `archive/` under its
old name. This table maps each old module of the final pipeline to its new one. The code before the change is at
tag `pre-restructure`.

Not listed: modules that kept their name, and archived modules, which keep their old dotted name under `archive/`
(`repro.stage12.x` is `archive/repro/stage12/x.py`). `wattbot.cp_vote` (exact E5 vote, used only by the
`frozen_cp` profile) is `archive/wattbot_research/exact_vote.py`.

## (top level)

| Old | New |
|---|---|
| `wattbot.credential_security` | `wattbot.credentials` |

## corpus

| Old | New |
|---|---|
| `wattbot.chunking` | `wattbot.corpus.chunking` |
| `wattbot.download` | `wattbot.corpus.download` |
| `repro.stage13.extraction_cache` | `wattbot.corpus.extraction_cache` |
| `wattbot.indexing` | `wattbot.corpus.indexing` |
| `wattbot.parsing` | `wattbot.corpus.parsing` |
| `wattbot.pdf_tables` | `wattbot.corpus.pdf_tables` |
| `wattbot.corpus` | `wattbot.corpus.store` |
| `wattbot.table_geometry` | `wattbot.corpus.table_geometry` |

## evidence

| Old | New |
|---|---|
| `repro.stage18a` | `wattbot.evidence` |
| `repro.stage18c.evidence_bundles` | `wattbot.evidence.bundles` |
| `wattbot.native_c2_challenger` | `wattbot.evidence.c2_requests` |
| `wattbot.evidence_chains` | `wattbot.evidence.chains` |
| `wattbot.cp_evidence_completion` | `wattbot.evidence.completion` |
| `repro.stage18b.demand_manifest` | `wattbot.evidence.demand_manifest` |
| `wattbot.evidence_gap_recovery` | `wattbot.evidence.gap_recovery` |
| `repro.stage18a.lineage` | `wattbot.evidence.lineage` |
| `wattbot.evidence_ordering` | `wattbot.evidence.ordering` |
| `repro.post_oracle` | `wattbot.evidence.post_packer` |
| `repro.post_oracle.guarded_planner` | `wattbot.evidence.post_packer.guarded_planner` |
| `repro.post_oracle.evidence_prioritization` | `wattbot.evidence.post_packer.prioritization` |
| `repro.post_oracle.prompt_placement` | `wattbot.evidence.post_packer.prompt_placement` |
| `repro.post_oracle.selective_recovery` | `wattbot.evidence.post_packer.selective_recovery` |
| `repro.post_oracle.run_rv2_s_offline_gates` | `wattbot.evidence.post_packer.table_descent` |
| `repro.post_oracle.prv_unified` | `wattbot.evidence.post_packer.unified` |
| `wattbot.question_requirements` | `wattbot.evidence.question_requirements` |
| `wattbot.cp_requirements` | `wattbot.evidence.requirements` |
| `wattbot.stage10a_evidence_recovery` | `wattbot.evidence.same_document_recovery` |
| `wattbot.evidence_selection` | `wattbot.evidence.selection` |
| `wattbot.semantic_proof_integration` | `wattbot.evidence.semantic_navigation` |
| `wattbot.semantic_runtime` | `wattbot.evidence.semantic_runtime` |
| `wattbot.structure_aware` | `wattbot.evidence.structure_aware` |
| `repro.stage18c.c2_unit_recovery` | `wattbot.evidence.unit_recovery` |
| `wattbot.upstream_mechanisms` | `wattbot.evidence.upstream_mechanisms` |

## generation

| Old | New |
|---|---|
| `repro.stage18b` | `wattbot.generation` |
| `repro.stage17.answer_contract_v2` | `wattbot.generation.answer_contract` |
| `wattbot.cp_inference` | `wattbot.generation.answer_stage` |
| `wattbot.api_budget` | `wattbot.generation.api_budget` |
| `wattbot.campaign_authorization` | `wattbot.generation.campaign_authorization` |
| `repro.cp_runtime.conditional_scope` | `wattbot.generation.conditional_scope` |
| `wattbot.llm_io` | `wattbot.generation.llm_io` |
| `repro.stage15.stage15_runner` | `wattbot.generation.native_answer` |
| `wattbot.openrouter_resume` | `wattbot.generation.openrouter_resume` |
| `repro.stage18b.planner_controls` | `wattbot.generation.planner` |
| `repro.cp_runtime.live_p1_repair` | `wattbot.generation.planner_repair` |
| `wattbot.planning` | `wattbot.generation.planning` |
| `wattbot.prompts` | `wattbot.generation.prompts` |
| `wattbot.generation` | `wattbot.generation.reservations` |
| `wattbot.run_budget` | `wattbot.generation.run_budget` |
| `wattbot.cp_scope_v2` | `wattbot.generation.scope_prompt` |
| `wattbot.submission_budget` | `wattbot.generation.submission_budget` |
| `wattbot.transport` | `wattbot.generation.transport` |

## grounding

| Old | New |
|---|---|
| `wattbot.cp_layer2` | `wattbot.grounding.answer_locked_citation` |
| `wattbot.cp_citation_lock` | `wattbot.grounding.citation_lock` |
| `wattbot.cp_api_verifier` | `wattbot.grounding.citation_packet` |
| `repro.cp_runtime.contrastive_verifier` | `wattbot.grounding.contrastive_verifier` |
| `wattbot.numeric` | `wattbot.grounding.numeric` |
| `wattbot.operand_verification` | `wattbot.grounding.operand_verification` |
| `wattbot.cp_primary_attribution` | `wattbot.grounding.primary_attribution` |
| `wattbot.scientific` | `wattbot.grounding.scientific` |
| `wattbot.scientific_policy` | `wattbot.grounding.scientific_policy` |
| `wattbot.cp_slot_verifier` | `wattbot.grounding.slot_verifier` |
| `wattbot.cp_evirag_e5` | `wattbot.grounding.strategy_vote` |
| `wattbot.cp_tolerance` | `wattbot.grounding.tolerance_vote` |
| `wattbot.verification` | `wattbot.grounding.verification` |
| `repro.cp_runtime.verifier_stage` | `wattbot.grounding.verifier_stage` |

## native

| Old | New |
|---|---|
| `repro.stage8f.native_ab_runner` | `wattbot.native.ab_runner` |
| `repro.stage8f.run_ablation` | `wattbot.native.ablation` |
| `repro.stage9.native_ab_runner` | `wattbot.native.answer_contract_runner` |
| `wattbot.backbone_protocol` | `wattbot.native.backbone_protocol` |
| `repro.native_a_vs_bd_c2.eval` | `wattbot.native.bd_c2_builder` |
| `repro.stage9_b_bd_bf_executor` | `wattbot.native.bd_executor` |
| `repro.stage9_b_bd_bf_native` | `wattbot.native.bd_requests` |
| `wattbot.benchmark` | `wattbot.native.benchmark` |
| `repro.full_development_evaluation.campaign_phases` | `wattbot.native.campaign_phases` |
| `repro.full_development_evaluation.campaign_phasewise_resume` | `wattbot.native.campaign_phasewise` |
| `repro.full_development_evaluation.campaign_resume_final` | `wattbot.native.campaign_resume` |
| `repro.full_development_evaluation.campaign_runner` | `wattbot.native.campaign_runner` |
| `repro.stage8d.run_evidence_quality` | `wattbot.native.evidence_quality` |
| `wattbot.kohaku_live` | `wattbot.native.kohaku_live` |
| `wattbot.kohaku_production` | `wattbot.native.kohaku_production` |
| `wattbot.kohaku_recovery` | `wattbot.native.kohaku_recovery` |
| `repro.stage8f.native_multiarm_runner` | `wattbot.native.multiarm` |
| `repro.stage11a.prepare_new_question` | `wattbot.native.new_question` |
| `repro.stage8d.run_offline` | `wattbot.native.offline_replay` |
| `wattbot.paperqa_agent` | `wattbot.native.paperqa_agent` |
| `wattbot.paperqa_runtime` | `wattbot.native.paperqa_runtime` |
| `wattbot.paperqa_sources` | `wattbot.native.paperqa_sources` |
| `wattbot.production_run` | `wattbot.native.production_run` |
| `wattbot.runner` | `wattbot.native.runner` |
| `wattbot.scientific_run` | `wattbot.native.scientific_run` |
| `wattbot.submission_run` | `wattbot.native.submission_run` |
| `repro.native_a_vs_bd_c2.table_group_fix` | `wattbot.native.table_group_fix` |
| `wattbot.pipeline` | `wattbot.native.vertical_slice` |

## pipeline

| Old | New |
|---|---|
| `repro.cp_runtime` | `wattbot.pipeline` |
| `repro.stage17` | `wattbot.pipeline` |
| `repro.cp_runtime.__main__` | `wattbot.pipeline.__main__` |
| `repro.cp_runtime.assembly` | `wattbot.pipeline.assembly` |
| `repro.stage17.submit_pipeline` | `wattbot.pipeline.builder` |
| `repro.cp_runtime.pipeline_config` | `wattbot.pipeline.config` |
| `repro.cp_runtime.mock_pipeline` | `wattbot.pipeline.dispatch` |
| `repro.cp_runtime.evidence_completion_regen` | `wattbot.pipeline.evidence_completion_pass` |
| `repro.cp_runtime.evirag_retrieval_regen` | `wattbot.pipeline.role_retrieval_pass` |
| `repro.cp_runtime.run_profile` | `wattbot.pipeline.run` |
| `repro.cp_runtime.profiles` | `wattbot.pipeline.runtime` |
| `repro.cp_runtime.submission` | `wattbot.pipeline.sharded` |

## retrieval

| Old | New |
|---|---|
| `repro.cp_runtime.frozen_b5` | `wattbot.retrieval.b5_settings` |
| `wattbot.cp_evirag_graph` | `wattbot.retrieval.claim_graph` |
| `wattbot.dense` | `wattbot.retrieval.dense` |
| `wattbot.stage8d_hybrid` | `wattbot.retrieval.dense_preserving` |
| `repro.stage18f` | `wattbot.retrieval.expansion` |
| `repro.stage18f.protected_expansion` | `wattbot.retrieval.expansion.protected` |
| `wattbot.fusion` | `wattbot.retrieval.fusion` |
| `wattbot.retrieval` | `wattbot.retrieval.hybrid` |
| `repro.stage18c` | `wattbot.retrieval.lexical` |
| `repro.stage18c.retrieval_controls` | `wattbot.retrieval.lexical.controls` |
| `repro.stage18c.run_stage18c_eval` | `wattbot.retrieval.lexical.replay` |
| `repro.stage18c.sentence_stitching` | `wattbot.retrieval.lexical.sentence_stitching` |
| `repro.stage13.retrieval_ablation` | `wattbot.retrieval.lexical_depth` |
| `repro.stage13.lexical_e2e` | `wattbot.retrieval.lexical_e2e` |
| `repro.stage13.lexical_ranking` | `wattbot.retrieval.lexical_ranking` |
| `wattbot.neural_assets` | `wattbot.retrieval.neural_assets` |
| `wattbot.neural_backend` | `wattbot.retrieval.neural_backend` |
| `wattbot.neural_context` | `wattbot.retrieval.neural_context` |
| `repro.stage16` | `wattbot.retrieval.packing` |
| `repro.stage16.fusion_packer` | `wattbot.retrieval.packing.base` |
| `repro.stage16.builder_restore` | `wattbot.retrieval.packing.builder_restore` |
| `repro.stage16.run_controlled_eval` | `wattbot.retrieval.packing.controlled_eval` |
| `repro.stage16.fusion_packer_v2` | `wattbot.retrieval.packing.packer` |
| `wattbot.requirement_query_expansion` | `wattbot.retrieval.query_expansion` |
| `wattbot.reranking` | `wattbot.retrieval.reranking` |
| `wattbot.cp_unified_retrieval` | `wattbot.retrieval.role_depth` |
| `wattbot.cp_evirag_retrieval` | `wattbot.retrieval.role_retrieval` |
| `wattbot.scope_selection` | `wattbot.retrieval.scope_selection` |
| `wattbot.cp_source_local` | `wattbot.retrieval.source_local` |
| `wattbot.source_selection` | `wattbot.retrieval.source_selection` |
| `wattbot.stage8d_sources` | `wattbot.retrieval.source_spans` |
| `wattbot.sparse` | `wattbot.retrieval.sparse` |

## submission

| Old | New |
|---|---|
| `wattbot.submission_csv` | `wattbot.submission.csv_export` |
| `repro.cp_runtime.numeric_normalize` | `wattbot.submission.numeric_normalize` |
| `wattbot.answer_serialization` | `wattbot.submission.serialization` |

## visual

| Old | New |
|---|---|
| `repro.cp_runtime.a1e0_api` | `wattbot.visual.a1e0_api` |
| `repro.cp_runtime.a1e0_single_gpu` | `wattbot.visual.a1e0_gpu` |
| `repro.cp_runtime.visual_assets` | `wattbot.visual.assets` |
| `wattbot.figure_evidence` | `wattbot.visual.figure_evidence` |
| `repro.stage12.figure_ties` | `wattbot.visual.figure_ties` |
| `repro.stage14_gave.binding` | `wattbot.visual.gave.binding` |
| `repro.stage14_gave.chartdete` | `wattbot.visual.gave.chartdete` |
| `repro.stage14_gave.gpu_guard` | `wattbot.visual.gave.gpu_guard` |
| `repro.stage14_gave.native_integration` | `wattbot.visual.gave.integration` |
| `repro.stage14_gave.ocr` | `wattbot.visual.gave.ocr` |
| `repro.stage14_gave.qwen_evidence` | `wattbot.visual.gave.qwen_evidence` |
| `repro.stage14_gave.native_integration_v6` | `wattbot.visual.gave.receipts` |
| `repro.stage14_gave.storage` | `wattbot.visual.gave.storage` |
| `repro.stage14_gave.structural` | `wattbot.visual.gave.structural` |
| `repro.stage17.live_visual_runtime` | `wattbot.visual.live_runtime` |
| `repro.stage14_rafr` | `wattbot.visual.rafr` |
| `repro.stage14_rafr.rafr_adapter` | `wattbot.visual.rafr.admission` |
| `repro.stage14_rafr.figure_inventory` | `wattbot.visual.rafr.figure_inventory` |
| `repro.stage14_rafr.rafr_ranker` | `wattbot.visual.rafr.ranker` |
| `repro.stage14_rafr.vl_reranker` | `wattbot.visual.rafr.vl_reranker` |
| `repro.stage15.raster_evidence_context` | `wattbot.visual.raster_context` |
| `repro.cp_runtime.visual_setup` | `wattbot.visual.setup` |
| `wattbot.figure_vector_extractor` | `wattbot.visual.vector_figures` |
