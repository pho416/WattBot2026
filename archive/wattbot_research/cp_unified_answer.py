"""Unified answer stage: ONE M1 call by default; graph-informed when claim relationships matter; extra calls only on a concrete trigger.

  - effective request = Scope v2 over the unified context (as production);
  - first call: the production prompt over the unified context (acceptance test: a standalone graph-informed call bound different operands);
  - gated questions (cross-source / reconciliation / ratio, wattbot.retrieval.claim_graph.applies): the EviRAG claim graph (graph.rs port:
    atomic claims with provenance, Jina cosine pairs, supports/contradicts/neutral with the comparable-outcome rule, CDA-7 causes, signed
    Louvain) is built over the most question-relevant passages of the unified context; it detects cross-source contradictions and drives
    the graph-informed second sample;
  - targeted extra reasoning only when (a) the first answer is is_blank (unsupported) or (b) the graph holds a contradiction between claims of
    different sources: sample 2 = evidence-centric (EviRAG structured) strategy; if it agrees with sample 1 (tolerance clustering) we stop,
    sample 2 is graph-informed when a graph exists (else evidence-centric); otherwise sample 3 = skeptic and the tolerance quorum (2 of 3) decides, falling back to sample 1. No mandatory voting;
  - the deterministic verifier and the conditional Layer 2 citation lock run exactly as in production.
"""
from __future__ import annotations

import copy
import re

from wattbot.generation.scope_prompt import make_scope_v2_request
from wattbot.grounding.tolerance_vote import select_e5_vote, should_run_layer2_citation_lock
from wattbot.grounding.answer_locked_citation import run_layer2_citation_lock
from wattbot.grounding.strategy_vote import EVIDENCE_CENTRIC, SKEPTIC
from wattbot.retrieval import claim_graph as eg


def _append_system(effective, text):
    out = copy.deepcopy(effective)
    out['messages'][0]['content'] += '\n\n' + text
    return out


def cross_source_contradiction(graph) -> bool:
    if not graph:
        return False
    doc = {c['id']: c['doc_id'] for c in graph.get('claims') or []}
    return any(e['label'] == 'contradicts' and doc.get(e['source']) != doc.get(e['target']) for e in graph.get('edges') or [])


def run_unified_answer_stage(request, question, unit, *, metadata_index, dispatch, parse_native_answer, validate_and_ground_citations,
                             verifier=None, embed=None):
    effective = make_scope_v2_request(request, enabled=True)
    visible = set(re.findall(r'\[ref_id=([A-Za-z0-9_.-]+)', effective['messages'][1]['content']))
    graph_receipt, graph, rendered = None, None, ''
    if eg.applies(question, unit) and embed is not None:
        try:
            graph = eg.build_graph(effective, question, dispatch=dispatch, embed=embed)
            rendered = eg.render(graph)
            graph_receipt = {'passages': [(p['chunk_id'], p['ref_id']) for p in graph['passages']], 'claims': len(graph['claims']),
                             'pairs': graph['pairs'], 'edges': graph['edges'], 'communities': graph['communities'], 'used': bool(rendered)}
        except Exception as ex:                                   # graph failure -> plain production prompt
            graph_receipt = {'error': f'{type(ex).__name__}: {ex}', 'used': False}
    first = effective                                             # production prompt first (a standalone graph-informed sample was less precise)

    def sample(body, strategy, required):
        resp = dispatch(body)
        ch = resp.get('choices') or []
        raw = ch[0].get('message', {}).get('content') if len(ch) == 1 and ch[0].get('finish_reason') == 'stop' else None
        if not isinstance(raw, str) or not raw:
            if required:
                raise ValueError('M1 response missing, empty or non-stop')
            return None
        parsed = parse_native_answer(raw, question, unit, deterministic_v2=True)
        grounded, receipt = validate_and_ground_citations(parsed, visible_refs=visible, metadata_index=metadata_index)
        return {'raw': raw, 'parsed': grounded, 'grounding': receipt, 'strategy': strategy}

    samples = [sample(first, 'production', True)]
    blank = str(samples[0]['parsed'].get('answer_value')) == 'is_blank'
    trigger = 'unsupported_answer' if blank else ('cross_source_contradiction' if cross_source_contradiction(graph) else None)
    selected, decision = 0, {'decision': 'SINGLE_CALL', 'selected_index': 0}
    if trigger:
        second = (rendered, 'graph_informed') if rendered else (EVIDENCE_CENTRIC, 'evidence_centric')   # graph reasoning where it is targeted
        for addendum, name in (second, (SKEPTIC, 'skeptic')):
            s = sample(_append_system(first, addendum), name, False)
            if s is not None:
                samples.append(s)
            vote = select_e5_vote(samples, quorum=2, max_samples=3)
            if vote['selected_index'] is not None:
                selected, decision = vote['selected_index'], vote
                break
        else:
            decision = {**vote, 'decision': 'FALLBACK_FIRST_SAMPLE', 'selected_index': 0}
    decision['trigger'] = trigger
    chosen = samples[selected]
    final_raw, layer2, vreceipt = chosen['raw'], None, None
    l2_parsed, l2_grounding = chosen['parsed'], chosen['grounding']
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
    return {'output': final_grounded, 'samples': samples, 'selected_index': selected, 'selection': decision, 'layer2': layer2,
            'final_grounding': final_receipt, 'verifier': vreceipt, 'graph': graph_receipt}
