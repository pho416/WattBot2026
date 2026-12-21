"""Retained B5 construction settings for the Stage 17 CP builder, as a reversible context manager.

Lifted verbatim from the verified host-side q015 reference (outputs/research/cp_local_execution_diagnosis_20261201/trace_q015_b5.py):
historical depth-192 fusion, R1-C unit recovery regex, and conditional protected post-pack expansion (4000 B).
RAFR/V1 stay controlled by SubmissionPipelineConfig; nothing here changes algorithms, only restores the frozen configuration.
"""
from __future__ import annotations

import contextlib
import re
import sqlite3

EXPANSION_BYTES = 4000
FUSION_DEPTH = 192


@contextlib.contextmanager
def frozen_b5_config(packer_query_top1: bool = False):
    from wattbot.retrieval import lexical_ranking as lr, lexical_e2e as le
    from wattbot.pipeline import builder as s17
    from wattbot.evidence.unit_recovery import BASELINE_UNIT_RE, PUE_WUE_UNIT_RE
    from wattbot.retrieval.expansion.protected import apply_protected_post_pack_expansion
    from wattbot.evidence import same_document_recovery as s10a
    strip = lambda p: p.pattern.removeprefix('(?i)')  # noqa: E731
    saved = (le.FUSION_LIST_DEPTH, s10a.UNIT_RE, s17.fusion_preserving_select_and_pack_v2)
    with sqlite3.connect(f"file:{lr.FTS.as_posix()}?mode=ro", uri=True) as db:
        node_lookup = {nid: {"node_id": nid, "document_id": doc, "page": pg, "kind": kind, "text": txt}
                       for nid, doc, pg, kind, txt in db.execute("SELECT node_id,document_id,page,kind,text FROM node_fts")}
    original = saved[2]

    def packer_with_protected_expansion(dense, candidates, queries, **kwargs):
        selected, receipt = original(dense, candidates, queries, **kwargs, **({'query_top1_admission': True} if packer_query_top1 else {}))
        expanded, _ = apply_protected_post_pack_expansion(selected, dense_count=len(dense), node_lookup=node_lookup,
                                                          expansion_byte_budget=EXPANSION_BYTES)
        return expanded, receipt
    le.FUSION_LIST_DEPTH = FUSION_DEPTH
    s10a.UNIT_RE = re.compile(f"(?:{strip(BASELINE_UNIT_RE)})|(?:{strip(PUE_WUE_UNIT_RE)})", re.I)
    s17.fusion_preserving_select_and_pack_v2 = packer_with_protected_expansion
    try:
        yield
    finally:
        le.FUSION_LIST_DEPTH, s10a.UNIT_RE, s17.fusion_preserving_select_and_pack_v2 = saved
