"""EviRAG x WattBot: strategy-diverse E5 (integrates EviRAG mechanisms into the EXISTING answer stage; no new pipeline, no extra calls).

Upstream: github.com/amethystani/evirag-bench @ 1ee7e4ab9a9ebc3cfd26c55993e27657ae93dee6 (MIT). Reused, adapted to exact answers:
  - the single-call "structured" prompt (src/pipeline.rs: identify viewpoints -> evidence per viewpoint -> weaknesses -> why sources disagree),
    which the paper's own control shows recovers most of the full pipeline's gain at 1/14 of the calls;
  - the skeptic retrieval objective ("null results, criticism, and contradictory findings", src/retrieval.rs ROLES) and the counterfactual aim
    ("alternative explanations, populations"), applied as a reasoning objective over the already-retrieved context;
  - the CDA-7 disagreement causes (src/graph.rs CDA7) and the contradiction rule "incompatible claims about comparable outcomes".
Not reused: Ollama/Rust runtime, per-chunk claim extraction and pairwise labelling calls, signed Louvain, multi-view synthesis (WattBot needs one
exact answer).

The production E5 draws up to 5 identical-prompt samples; on exposed data they never contained a correct candidate the first sample lacked. Here the
same budget draws DIFFERENT reasoning strategies over the identical request (planner, retrieval, packing, recovery and context unchanged):
  sample 1 = production prompt; sample 2 = evidence-centric (EviRAG structured); sample 3 = skeptic/contrastive.
Selection: tolerance-E5 clustering with quorum 2 over at most 3 samples (stops after 2 if they agree); no quorum -> sample 1 (production).
Verifier and Layer 2 then run exactly as in production.
"""
from __future__ import annotations

import copy
import re

from wattbot.generation.scope_prompt import make_scope_v2_request
from wattbot.grounding.tolerance_vote import select_e5_vote, should_run_layer2_citation_lock
from wattbot.grounding.answer_locked_citation import run_layer2_citation_lock

CDA7 = 'methodological, population, temporal, operational (different definitions or measures), statistical, theoretical, replication'
EVIDENCE_CENTRIC = (
    "Evidence-centric procedure (do it in your explanation before answering): (1) identify every distinct candidate value or term in the passages "
    "for exactly what the question asks, with the passage ref_id, and note when a passage only restates a figure reported by another work; "
    "(2) for each candidate, check entity, attribute, scope or population, time period, unit and statistical role against the question; "
    f"(3) when candidates disagree, state the reason ({CDA7}) and treat them as conflicting only if they are incompatible claims about comparable "
    "outcomes; (4) answer with the single candidate that matches the question, using the source's own complete term; (5) cite the work that "
    "reports the selected value. Keep the existing JSON contract.")
SKEPTIC = (
    "Skeptical check (do it in your explanation before answering): first form your provisional answer, then actively search the passages for "
    "evidence that contradicts, qualifies or narrows it - a different population, time period, definition, measurement method, unit or "
    "statistical role, or a null or opposite finding. Keep the provisional answer only if it survives this check; otherwise answer with the "
    "candidate that matches the question exactly. Do not abstain unless no passage supports the asked quantity. Keep the existing JSON contract.")
STRATEGIES = (None, EVIDENCE_CENTRIC, SKEPTIC)


def _with_strategy(effective: dict, addendum: str | None) -> dict:
    if not addendum:
        return effective
    out = copy.deepcopy(effective)
    out['messages'][0]['content'] += '\n\n' + addendum
    return out


def run_evirag_answer_stage(request, question, unit, *, metadata_index, dispatch, parse_native_answer, validate_and_ground_citations,
                            serialize, verifier=None, graph_lite=False, embed=None, graph_boost=()):
    """Drop-in for wattbot.generation.answer_stage.run_cp_answer_stage(candidate_v2=True) with strategy-diverse samples."""
    effective = make_scope_v2_request(request, enabled=True)
    visible = set(re.findall(r'\[ref_id=([A-Za-z0-9_.-]+)', effective['messages'][1]['content']))
    samples, decision, selected = [], None, None
    graph_receipt = None
    for k, addendum in enumerate(STRATEGIES):
        body = _with_strategy(effective, addendum)
        if k == 1 and graph_lite:
            # graph-lite (EviRAG graph.rs, question-conditioned) REPLACES the evidence-centric sample for gated questions
            # EviRAG claim graph (graph.rs port) REPLACES the evidence-centric sample for gated questions
            from wattbot.retrieval import claim_graph as eg
            if eg.applies(question, unit) and embed is not None:
                try:
                    g = eg.build_graph(effective, question, dispatch=dispatch, embed=embed, boost=graph_boost)
                    rendered = eg.render(g)
                    graph_receipt = {'passages': [(p['chunk_id'], p['ref_id']) for p in g['passages']], 'claims': len(g['claims']),
                                     'pairs': g['pairs'], 'edges': g['edges'], 'communities': g['communities'], 'used': bool(rendered)}
                    if rendered:
                        body = copy.deepcopy(effective); body['messages'][0]['content'] += '\n\n' + rendered
                except Exception as ex:                        # graph failure -> keep the evidence-centric strategy
                    graph_receipt = {'error': f'{type(ex).__name__}: {ex}', 'used': False}
        response = dispatch(body)
        choices = response.get('choices') or []
        if len(choices) != 1 or choices[0].get('finish_reason') != 'stop':
            if k == 0:
                raise ValueError('M1 response missing or non-stop')
            continue                                  # a failed alternative strategy never blocks the production sample
        raw = choices[0].get('message', {}).get('content')
        if not isinstance(raw, str) or not raw:
            if k == 0:
                raise ValueError('M1 response empty')
            continue
        parsed = parse_native_answer(raw, question, unit, deterministic_v2=True)
        grounded, receipt = validate_and_ground_citations(parsed, visible_refs=visible, metadata_index=metadata_index)
        strategy = ('production', 'evidence_centric', 'skeptic')[k]
        if k == 1 and graph_receipt and graph_receipt.get('used'):
            strategy = 'evirag_graph'
        samples.append({'raw': raw, 'parsed': grounded, 'grounding': receipt, 'strategy': strategy})
        decision = select_e5_vote(samples, quorum=2, max_samples=3)
        selected = decision['selected_index']
        if selected is not None:
            break
    if selected is None:
        selected = 0
        decision = {**(decision or {}), 'decision': 'FALLBACK_PRODUCTION_SAMPLE', 'selected_index': 0}
    chosen = samples[selected]
    final_raw, layer2, vreceipt = chosen['raw'], None, None
    l2_parsed, l2_grounding = chosen['parsed'], chosen['grounding']
    # the verifier and Layer 2 see the production effective request (identical context), exactly as in production
    if verifier is not None:
        final_raw, vreceipt = verifier(effective, final_raw)
        if final_raw != chosen['raw']:
            l2_parsed, l2_grounding = validate_and_ground_citations(parse_native_answer(final_raw, question, unit, deterministic_v2=True),
                                                                    visible_refs=visible, metadata_index=metadata_index)
    if should_run_layer2_citation_lock(l2_parsed, l2_grounding):
        final_raw, layer2 = run_layer2_citation_lock(effective, final_raw, question, unit, metadata_index=metadata_index, transport=dispatch,
                                                     parse_native_answer=parse_native_answer,
                                                     validate_and_ground_citations=validate_and_ground_citations)
    final_parsed = parse_native_answer(final_raw, question, unit, deterministic_v2=True)
    final_grounded, final_receipt = validate_and_ground_citations(final_parsed, visible_refs=visible, metadata_index=metadata_index)
    return {'output': serialize(final_grounded), 'samples': samples, 'selected_index': selected, 'selection': decision,
            'layer2': layer2, 'final_grounding': final_receipt, 'verifier': vreceipt, 'graph_lite': graph_receipt}
