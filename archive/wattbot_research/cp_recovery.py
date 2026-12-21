"""WP3 — Selective Targeted Evidence Recovery (Opt-In, Post-Packer-V2, Bounded Budget).

Reuses existing authenticated_kohaku_nodes_fts5.sqlite FTS5 index (no new retrieval models,
no duplication of C2 unit regexes, no gold evidence during inference).
Preserves 100% of original canonical Packer V2 selections and authenticated source spans.

Three deployable, question-and-runtime-conditioned recovery triggers:
  T_table_header: When a visible document contains a matching metric/year value in prose or
      a partial table snippet, recover adjacent/nearby table-header paragraph nodes from the
      same document that contain explicit question scope qualifiers (e.g. "US Average", year).
  T_second_doc: When the question explicitly requests a multi-document comparison/disagreement
      ("two documents", "differ", "disagree", "how many times", "while a later") and currently
      visible spans cover the core entity/metric in <=1 document, query FTS5 for high-overlap
      paragraphs/tables in OTHER documents containing the same entity + metric/unit.
  T_off_passage_section: When a visible document has a high-salience lexical match for the
      question's distinctive noun/verb terms in a section/page NOT yet covered by packed spans
      of that document, recover the top-1 highest-overlap paragraph from that document.

Separate bounded recovery byte budget (default 4,500 B), strictly non-evicting.
"""
from __future__ import annotations

import re
import sqlite3
from pathlib import Path
from typing import Any, Mapping, Sequence

from wattbot.evidence.requirements import extract_question_requirements
from wattbot_research.cp_sentence_stitching import stitch_same_paragraph_neighbors

_MULTI_DOC_RE = re.compile(
    r"(?i)\b(?:two documents|two papers|two studies|differ|disagree|how many times|while a later|compared to|ratio)\b"
)
_TABLE_HINT_RE = re.compile(r"(?i)\b(?:table\s+\d+|average|national|pue|wue|mwh|kwh|tco2|emissions|energy)\b")
_SCOPE_QUAL_RE = re.compile(r"(?i)\b(?:u\.?s\.?|united states|national|global|world|europe|eu|wisconsin|aws|google|openai|meta|microsoft|amazon)\b")
_WORD_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9\-/]*")
_STOP = {
    "what", "which", "when", "where", "who", "how", "does", "did", "was", "were", "are", "is",
    "the", "and", "for", "that", "this", "with", "from", "into", "about", "their", "there",
    "than", "then", "also", "only", "both", "each", "many", "much", "most", "more", "less",
    "have", "has", "had", "been", "being", "will", "would", "could", "should", "using", "used",
    "reported", "reports", "state", "across", "between", "within", "average", "total", "annual",
    "data", "center", "centers", "energy", "power", "water", "electricity", "model", "models",
    "analysis", "document", "documents", "paper", "papers", "figure", "figures", "value", "values",
}


def _distinctive_terms(question: str, answer_unit: str = "") -> list[str]:
    req = extract_question_requirements(question, answer_unit)
    out: list[str] = []
    seen: set[str] = set()
    for src in (list(req.entities) + list(req.distinctive_terms) + _WORD_RE.findall(question)):
        tok = src.strip()
        low = tok.lower()
        if len(low) >= 3 and low not in _STOP and low not in seen:
            out.append(tok)
            seen.add(low)
    return out[:14]


def _score_candidate_text(text: str, terms: Sequence[str], years: Sequence[str], scope_quals: Sequence[str]) -> float:
    low = text.lower()
    term_hits = sum(1 for t in terms if t.lower() in low)
    yr_hits = sum(1 for y in years if y in text)
    sc_hits = sum(1 for s in scope_quals if s.lower() in low)
    table_bonus = 1.2 if ("table" in low or re.search(r"\d+\.\d+", text)) else 0.0
    return term_hits * 1.5 + yr_hits * 1.2 + sc_hits * 1.5 + table_bonus


def run_selective_evidence_recovery(
    *,
    question: str,
    answer_unit: str,
    visible_doc_ids: Sequence[str],
    visible_node_ids: Sequence[str],
    visible_text: str,
    fts_db_path: Path,
    recovery_byte_budget: int = 4_500,
    max_recovered_spans: int = 3,
    enable_table_header_v2: bool = False,
    enable_child_descent_v2: bool = False,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Run deployable, non-evicting selective evidence recovery over FTS5."""
    req = extract_question_requirements(question, answer_unit)
    terms = _distinctive_terms(question, answer_unit)
    years = list(req.years)
    scope_quals = sorted(set(m.group(0) for m in _SCOPE_QUAL_RE.finditer(question)))
    vis_docs = list(dict.fromkeys(visible_doc_ids))
    vis_nodes_set = set(visible_node_ids)
    vis_low = visible_text.lower()

    candidates: list[dict[str, Any]] = []
    rejected: list[dict[str, Any]] = []
    triggers_fired: list[str] = []

    db = sqlite3.connect(f"file:{Path(fts_db_path).as_posix()}?mode=ro", uri=True)
    try:
        # Trigger 1: Table-header / scope-qualifier recovery within visible docs
        # Bounded doc scan: vis_docs[:10] in R v1, vis_docs[:25] in R v2 (retaining bounded search).
        if (scope_quals or years) and _TABLE_HINT_RE.search(question) and vis_docs:
            q_core = [t for t in terms if len(t) >= 3][:6]
            doc_limit = 25 if enable_table_header_v2 else 10
            for doc in vis_docs[:doc_limit]:
                rows = db.execute(
                    "SELECT node_id, document_id, page, kind, text FROM node_fts WHERE document_id=? AND kind='paragraph'",
                    (doc,),
                ).fetchall()
                best = None
                for nid, d, pg, k, txt in rows:
                    if nid in vis_nodes_set or len(txt) > 3200:
                        continue
                    tlow = txt.lower()
                    if not ("table" in tlow or "pue" in tlow or "wue" in tlow or "mwh" in tlow or "kwh" in tlow):
                        continue
                    has_scope = any(sq.lower() in tlow for sq in scope_quals) if scope_quals else True
                    has_yr = any(y in txt for y in years) if years else True
                    core_hits = sum(1 for t in q_core if t.lower() in tlow)
                    if has_scope and has_yr and core_hits >= 2:
                        sc = _score_candidate_text(txt, terms, years, scope_quals)
                        if enable_table_header_v2 and re.match(r"(?i)^\s*table\s+\d+\b", txt) and re.search(r"\d+\.\d+", txt) and (
                            (answer_unit and answer_unit.lower() not in ("is_blank", "none", "") and answer_unit.lower() in tlow)
                            or "average" in tlow
                        ):
                            sc += 4.5
                        if best is None or sc > best["score"]:
                            best = {"node_id": nid, "document_id": d, "page": pg, "kind": k, "text": txt, "score": sc, "trigger": "T_table_header"}
                if best and best["score"] >= 7.5:
                    if "T_table_header" not in triggers_fired:
                        triggers_fired.append("T_table_header")
                    candidates.append(best)

        # Trigger 2: Multi-document second-operand recovery
        # Fires when question explicitly asks for cross-doc comparison/disagreement/ratio and FTS5 has
        # a high-scoring paragraph/table matching entities + metrics not yet in visible_node_ids.
        if _MULTI_DOC_RE.search(question):
            entities = [e for e in req.entities if len(e) >= 3]
            search_toks = entities[:3] + [t for t in terms if t not in entities][:4]
            if search_toks:
                fts_q = " OR ".join(f'"{t}"' for t in search_toks[:5] if re.match(r"^[A-Za-z0-9\-]+$", t))
                if fts_q:
                    rows = db.execute(
                        "SELECT node_id, document_id, page, kind, text FROM node_fts WHERE kind='paragraph' AND node_fts MATCH ? ORDER BY bm25(node_fts) LIMIT 25",
                        (fts_q,),
                    ).fetchall()
                    for nid, d, pg, k, txt in rows:
                        if nid in vis_nodes_set or len(txt) > 3200:
                            continue
                        tlow = txt.lower()
                        # Must contain at least one primary entity (if entities exist) and a numeric value
                        if entities and not any(e.lower() in tlow for e in entities):
                            continue
                        if not re.search(r"\d+(?:\.\d+)?", txt):
                            continue
                        sc = _score_candidate_text(txt, terms, years, scope_quals)
                        if sc >= 5.5:
                            if "T_second_doc" not in triggers_fired:
                                triggers_fired.append("T_second_doc")
                            candidates.append({"node_id": nid, "document_id": d, "page": pg, "kind": k, "text": txt, "score": sc, "trigger": "T_second_doc"})

        # Trigger 3: Off-passage high-salience section recovery within visible documents
        # When enable_child_descent_v2=True and a matching parent paragraph exceeds 2,600 chars,
        # descend into its native KohakuRAG child sentence nodes ({para_id}:s%) and reuse
        # stitch_same_paragraph_neighbors (zero duplicate sentence recovery mechanism).
        if len(terms) >= 5 and vis_docs:
            split_terms = list(dict.fromkeys(
                [sub.lower() for t in terms for sub in re.split(r"[\-/]+", t) if len(sub) >= 3 and sub.lower() not in _STOP]
            ))
            for doc in vis_docs[:10 if enable_child_descent_v2 else 8]:
                rows = db.execute(
                    "SELECT node_id, document_id, page, kind, text FROM node_fts WHERE document_id=? AND kind='paragraph'",
                    (doc,),
                ).fetchall()
                best = None
                for nid, d, pg, k, txt in rows:
                    if nid in vis_nodes_set:
                        continue
                    tlow = txt.lower()
                    if len(txt) > 2600:
                        if not enable_child_descent_v2:
                            continue
                        # Match T_off_passage_section's salience gate on the parent paragraph before descending
                        parent_min_hits = max(4, int(len(split_terms) * 0.60))
                        if sum(1 for t in split_terms if t in tlow) < parent_min_hits:
                            continue
                        child_rows = db.execute(
                            "SELECT node_id, document_id, page, kind, text FROM node_fts WHERE document_id=? AND kind='sentence' AND node_id LIKE ?",
                            (doc, f"{nid}:s%"),
                        ).fetchall()
                        if not child_rows:
                            continue
                        child_lookup = {
                            cr[0]: {"document_id": cr[1], "page": cr[2], "kind": cr[3], "text": cr[4]}
                            for cr in child_rows
                        }
                        child_min_hits = max(3, int(len(split_terms) * 0.45))
                        best_child = None
                        for cnid, cd, cpg, ck, ctxt in child_rows:
                            if cnid in vis_nodes_set:
                                continue
                            clow = ctxt.lower()
                            chits = sum(1 for t in split_terms if t in clow)
                            if chits >= child_min_hits:
                                csc = chits * 2.2 + sum(1 for sq in scope_quals if sq.lower() in clow) * 1.2
                                if best_child is None or csc > best_child[0]:
                                    best_child = (csc, cnid, cd, cpg, ck, ctxt)
                        if best_child and best_child[0] >= 6.6:
                            csc, cnid, cd, cpg, ck, ctxt = best_child
                            st = stitch_same_paragraph_neighbors(cnid, child_lookup, window=1, max_stitched_chars=2400)
                            stitched_txt = st.stitched_text if st.was_stitched else ctxt
                            if best is None or csc > best["score"]:
                                best = {
                                    "node_id": cnid, "document_id": cd, "page": cpg, "kind": "sentence_stitched",
                                    "text": stitched_txt, "score": csc, "trigger": "T_off_passage_child_descent",
                                    "parent_paragraph_id": nid, "stitched_ids": list(st.stitched_node_ids),
                                }
                        continue
                    distinct_hits = sum(1 for t in terms if t.lower() in tlow)
                    if distinct_hits >= max(5, int(len(terms) * 0.60)):
                        sc = _score_candidate_text(txt, terms, years, scope_quals)
                        if best is None or sc > best["score"]:
                            best = {"node_id": nid, "document_id": d, "page": pg, "kind": k, "text": txt, "score": sc, "trigger": "T_off_passage_section"}
                if best and best["score"] >= (6.6 if best["trigger"] == "T_off_passage_child_descent" else 8.5):
                    if best["trigger"] not in triggers_fired:
                        triggers_fired.append(best["trigger"])
                    candidates.append(best)
    finally:
        db.close()

    # Deduplicate by node_id, rank by trigger priority (never let child-descent crowd out table_header/second_doc) then score
    by_nid: dict[str, dict[str, Any]] = {}
    for c in candidates:
        if c["node_id"] not in by_nid or c["score"] > by_nid[c["node_id"]]["score"]:
            by_nid[c["node_id"]] = c
    _trig_prio = {"T_table_header": 0, "T_second_doc": 0, "T_off_passage_section": 1, "T_off_passage_child_descent": 1}
    ranked = sorted(by_nid.values(), key=lambda x: (_trig_prio.get(x["trigger"], 1), -x["score"], x["node_id"]))

    selected: list[dict[str, Any]] = []
    used_bytes = 0
    for c in ranked:
        if len(selected) >= max_recovered_spans:
            rejected.append({"node_id": c["node_id"], "trigger": c["trigger"], "reason": "max_spans_reached"})
            continue
        # Skip if 80-char core substring already visible verbatim
        probe = c["text"].strip()[:100].lower()
        if probe and probe in vis_low:
            rejected.append({"node_id": c["node_id"], "trigger": c["trigger"], "reason": "already_visible_verbatim"})
            continue
        span_bytes = len(c["text"].encode("utf-8")) + 96
        if used_bytes + span_bytes > recovery_byte_budget:
            rejected.append({"node_id": c["node_id"], "trigger": c["trigger"], "reason": "recovery_byte_budget_exceeded"})
            continue
        selected.append(c)
        used_bytes += span_bytes

    receipt = {
        "triggers_fired": triggers_fired,
        "candidate_count": len(ranked),
        "selected_count": len(selected),
        "selected_node_ids": [s["node_id"] for s in selected],
        "selected_docs": sorted({s["document_id"] for s in selected}),
        "rejected_count": len(rejected),
        "rejected_sample": rejected[:5],
        "used_recovery_bytes": used_bytes,
        "recovery_byte_budget": recovery_byte_budget,
        "original_evidence_preserved": True,
    }
    return selected, receipt


def make_cp_recoverer(fts_db_path: Path):
    """Bind the historical R-v2 selector to the canonical CP constructor.

    The index is caller-supplied and opened read-only by the selector. The
    renderer must have emitted the visible source tags used by the baseline.
    """
    path = Path(fts_db_path)

    def recover(question, answer_unit, retrieval, base_request):
        message = base_request['messages'][1]['content']
        docs = list(dict.fromkeys(re.findall(r'\[ref_id=([A-Za-z0-9_.-]+)\]', message)))
        spans, _ = run_selective_evidence_recovery(
            question=question, answer_unit=answer_unit, visible_doc_ids=docs,
            visible_node_ids=retrieval['visible_node_ids'], visible_text=message,
            fts_db_path=path, recovery_byte_budget=4500, max_recovered_spans=3,
            enable_table_header_v2=True, enable_child_descent_v2=True)
        return spans

    return recover
