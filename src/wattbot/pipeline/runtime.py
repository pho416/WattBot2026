"""Opt-in canonical CP profiles sharing one upstream runtime (P0 -> guarded repair -> Stage 17 CP build -> answer stage).

  frozen_cp    = Frozen CP + original M1 + Exact Adaptive E5
  candidate_v2 = Frozen CP + M1-Scope v2 + Tolerance-Aware Adaptive E5 + Layer 2 Answer-Locked Citation

Every provider call (P0, each M1 sample, Layer 2) goes through ``MockCPRun._dispatch``: pinned provider/model, full-context
reservation, hard cap, settle-or-uncertain, no retry. The transport is injected; this module never creates a network client.
The existing native default candidate is untouched (nothing here is imported by it).
"""
from __future__ import annotations

import hashlib
import json
from typing import Callable

from wattbot.pipeline.assembly import wire_bytes
from wattbot.pipeline.dispatch import MockCPRun, PROVIDER
from wattbot.generation.native_answer import parse_native_answer
from wattbot.pipeline.builder import validate_and_ground_citations
from wattbot.generation.planner import PLANNER_PRESETS, run_planner
from wattbot.evidence.post_packer.unified import resolve_prv_planner_queries
from wattbot.pipeline.dispatch import MODEL
from wattbot.common import digest
from wattbot.grounding.citation_packet import CITATION_VERIFIER_SYSTEM
from wattbot.generation.answer_stage import run_cp_answer_stage

PROFILES = {
    'frozen_cp': {'candidate_v2': False},
    'candidate_v2': {'candidate_v2': True},
}


class CPProfileRun(MockCPRun):
    def run_profile_case(self, row: dict, *, profile: str, build_cp_request: Callable, metadata_index: dict,
                         p1_queries_by_q: dict | None = None, planner_preset: str = 'P0', config_fingerprint: str | None = None,
                         planner_repair: str = 'historical', p1_receipts: dict | None = None, scope_policy: str = 'v2', verifier: bool = False, source_local: bool = False, slot_verifier: bool = False):
        """``p1_queries_by_q``: optional saved P1 candidate queries for the guarded repair (default none: unchanged)."""
        if profile not in PROFILES:
            raise ValueError(f'unknown profile {profile!r}; expected {sorted(PROFILES)}')
        v2 = PROFILES[profile]['candidate_v2']
        if planner_preset not in ('P0', 'P1'):
            raise ValueError(f'undocumented planner preset {planner_preset!r}; allowed: P0 (historical baseline), P1 (opt-in challenger)')
        if verifier and not v2:
            raise ValueError('the deterministic verifier is a candidate_v2 component; frozen_cp must not enable it')
        if scope_policy not in ('v2', 'conditional_v21'):
            raise ValueError(f'undocumented scope policy {scope_policy!r}')
        if planner_repair not in ('historical', 'live_p1'):
            raise ValueError(f'undocumented planner repair mode {planner_repair!r}')
        if planner_repair == 'live_p1' and (planner_preset != 'P0' or p1_queries_by_q):
            raise ValueError('live_p1 repair requires the historical P0 planner and authenticated p1_receipts (not unauthenticated p1_queries_by_q)')
        qid, q, unit = row['id'], row['question'], row.get('answer_unit') or 'is_blank'
        if self.checkpoint.exists():
            prior = [r for r in (json.loads(l) for l in self.checkpoint.read_text().splitlines() if l.strip()) if r['question_id'] == qid]
            if len(prior) > 1:
                raise RuntimeError('duplicate checkpoint')
            if prior:
                if prior[0].get('profile') != profile:
                    raise ValueError('checkpoint was produced by a different profile')
                if prior[0].get('planner_preset', 'P0') != planner_preset:
                    raise ValueError('checkpoint was produced with a different planner preset')
                if prior[0].get('scope_policy', 'v2') != scope_policy:
                    raise ValueError('checkpoint was produced with a different scope policy')
                if prior[0].get('planner_repair_mode', 'historical') != planner_repair:
                    raise ValueError('checkpoint was produced with a different planner repair mode')
                if bool(prior[0].get('verifier_enabled', False)) != bool(verifier):
                    raise ValueError('checkpoint was produced with a different verifier setting')
                if bool(prior[0].get('slot_verifier_enabled', False)) != bool(slot_verifier):
                    raise ValueError('checkpoint was produced with a different slot-verifier setting')
                if bool(prior[0].get('source_local_enabled', False)) != bool(source_local):
                    raise ValueError('checkpoint was produced with a different source-local recovery setting')
                return prior[0]
        saved = {}

        def send_planner(body):
            response, effective = self._dispatch(body, qid=qid, stage='planner')
            saved['effective'] = effective
            return 200, json.dumps(response)
        receipt = run_planner(qid=qid, question=q, model_id=MODEL, cfg=PLANNER_PRESETS[planner_preset], send=send_planner)
        if receipt.get('fallback_reason') == 'provider_error':
            raise RuntimeError('planner dispatch failed; no fallback after uncertain transport')
        if planner_repair == 'live_p1':
            def send_p1(body):
                response, effective = self._dispatch(body, qid=qid, stage='planner_p1')
                saved['effective_p1'] = effective
                return 200, json.dumps(response)
            from wattbot.generation.planner_repair import resolve_conditional_p1_repair
            queries, repair = resolve_conditional_p1_repair(qid=qid, question=q, answer_unit=unit, p0_queries=receipt['queries'],
                                                           send_p1=send_p1, historical_receipts=p1_receipts)
        else:
            queries, repair = resolve_prv_planner_queries(qid=qid, question=q, answer_unit=unit, p0_queries=receipt['queries'],
                                                         p1_cache_by_q=p1_queries_by_q)
        request, provenance = build_cp_request(queries)
        if not provenance.get('visible_ref_ids'):
            raise ValueError('missing visible source receipt')
        source_local_receipt = None
        if source_local:
            if not v2:
                raise ValueError('source-local recovery is a candidate_v2 component; frozen_cp must not enable it')
            from wattbot.retrieval import lexical_ranking as _lr
            from wattbot.retrieval.source_local import source_local_recover
            request, source_local_receipt = source_local_recover(request, queries, fts_db_path=_lr.FTS)
        counter = {'n': 0}

        def dispatch(body):
            counter['n'] += 1
            is_l2 = body['messages'][0]['content'] == CITATION_VERIFIER_SYSTEM
            response, _ = self._dispatch(body, qid=qid, stage=f"{'layer2' if is_l2 else 'm1'}:{counter['n']}")
            return response
        verifier_fn = None
        if verifier:
            from wattbot.grounding.verifier_stage import apply_verifier

            def verifier_fn(effective, raw):
                import re as _re
                return apply_verifier(effective, raw, q, unit, parse_native_answer=parse_native_answer,
                                      validate_and_ground_citations=validate_and_ground_citations,
                                      visible=set(_re.findall(r'\[ref_id=([A-Za-z0-9_.-]+)', effective['messages'][1]['content'])), metadata_index=metadata_index)
        slot_fn = None
        if slot_verifier:
            if not v2:
                raise ValueError('the slot verifier is a candidate_v2 component; frozen_cp must not enable it')
            from wattbot.grounding.slot_verifier import apply_slot_verifier

            def slot_fn(effective, raw):
                return apply_slot_verifier(effective, raw, q, unit, dispatch=dispatch)
        out = run_cp_answer_stage(
            request, q, unit, candidate_v2=v2, metadata_index=metadata_index, dispatch=dispatch,
            parse_native_answer=parse_native_answer, validate_and_ground_citations=validate_and_ground_citations,
            serialize=lambda g: g, verifier=verifier_fn, slot_verifier=slot_fn)
        scope_routing = None
        if scope_policy == 'conditional_v21' and v2:
            from wattbot.generation.conditional_scope import routing, stage1_summary
            scope_routing = routing(unit, out['selection'])
            if scope_routing['eligible']:
                from wattbot.generation.scope_prompt import make_scope_v21_request
                scope_routing['stage1'] = stage1_summary(out)
                out = run_cp_answer_stage(
                    make_scope_v21_request(request, enabled=True), q, unit, candidate_v2=v2, metadata_index=metadata_index, dispatch=dispatch,
                    parse_native_answer=parse_native_answer, validate_and_ground_citations=validate_and_ground_citations, serialize=lambda g: g, verifier=verifier_fn)
                scope_routing['final_stage'] = 'scope_v2.1'
            else:
                scope_routing['final_stage'] = 'scope_v2'
        pred = out['output']
        record = {'question_id': qid, 'status': 'completed', 'profile': profile, 'planner_preset': planner_preset, 'planner_repair_mode': planner_repair, 'scope_policy': scope_policy, 'verifier_enabled': bool(verifier), 'verifier': out.get('verifier'), 'source_local_enabled': bool(source_local), 'slot_verifier_enabled': bool(slot_verifier), 'slot_verifier': out.get('slot_verifier'), 'source_local': source_local_receipt, 'scope_routing': scope_routing, 'config_fingerprint': config_fingerprint,
                  'request_sha256': digest(request), 'wire_sha256': hashlib.sha256(wire_bytes({**request, 'provider': PROVIDER})).hexdigest(),
                  'receipt': provenance, 'planner_request_sha256': digest(saved['effective']), 'planner_repair': repair,
                  'selected_index': out['selected_index'], 'selection': out['selection'], 'layer2': out['layer2'],
                  'sample_count': len(out['samples']), 'samples': out['samples'], 'final_grounding': out.get('final_grounding'), 'raw_content': out['samples'][out['selected_index']]['raw'],
                  'prediction': pred}
        with self.checkpoint.open('a', encoding='utf8') as f:
            f.write(json.dumps(record, ensure_ascii=False, default=str) + '\n')
            f.flush()
        return record


def stage17_builder_with_inputs(row: dict, *, visual_record: dict, build_dir, p1_queries_by_q: dict | None = None,
                                rafr_cache_seed_dir=None, cfg=None, packer_top1: bool = False):
    """Like mock_pipeline.stage17_builder, plus optional saved P1 queries and RAFR cache seed (both default off)."""
    import asyncio
    import tempfile
    from pathlib import Path
    from wattbot.retrieval.b5_settings import frozen_b5_config
    from wattbot.pipeline.builder import SubmissionPipelineConfig, run_unified_pipeline
    build_dir = Path(build_dir)
    if cfg is None:
        cfg = SubmissionPipelineConfig(enable_rafr_visual=True, enable_vl_reranker=True)

    def build(queries):
        inputs = {'rows': [row], 'p0_queries_by_q': {row['id']: queries}, 'visual_receipts_by_q': {row['id']: visual_record},
                  'p1_queries_by_q': dict(p1_queries_by_q or {})}
        build_dir.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix='cp-build-', dir=build_dir) as td:
            with frozen_b5_config(packer_query_top1=packer_top1):
                result = asyncio.run(run_unified_pipeline(mode='validate', out_dir=Path(td) / 'o', cfg=cfg, dry_run=True,
                                                          cp_offline_inputs=inputs, rafr_cache_seed_dir=rafr_cache_seed_dir))
            records = [json.loads(l) for l in Path(result['checkpoint']).read_text().splitlines() if l.strip()]
        if len(records) != 1 or records[0]['question_id'] != row['id']:
            raise RuntimeError('invalid Stage 17 build result')
        built = records[0]
        if built['receipt']['prv_planner'].get('final_queries') != queries:
            raise RuntimeError('Stage 17 guarded plan changed during reconstruction')
        return built['final_request'], built['receipt']
    return build
