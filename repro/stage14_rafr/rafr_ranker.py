"""Requirement-Aware Figure Retrieval (RAFR) trigger assessment and hybrid ranker.

Reuses existing C2/requirement concepts, BM25 lexical scoring, and local
BAAI/bge-small-en-v1.5 dense embeddings over context-enriched figure records.
No hard-coded question IDs, gold figure IDs, or gold answers.
"""
from __future__ import annotations

import hashlib
import json
import math
import re
import unicodedata
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Iterable, Mapping, Sequence

import numpy as np

from repro.stage14_rafr.figure_inventory import (
    resolve_visible_physical_pages,
    searchable_text,
)
from wattbot.figure_evidence import canonical_unit
from wattbot.native_c2_challenger import QUESTION_RE, REF_ID, UNIT_RE

_TOKEN_RE = re.compile(r"(?i)[a-z][a-z0-9]*(?:[-_/][a-z0-9]+)*|\d+(?:\.\d+)?%?")
_STOP = frozenset(
    "a an and are as at be been being by can could did do does for from had has have "
    "how if in into is it its may might more most much must no not of on or our over "
    "per said same should so some such than that the their them then there these they "
    "this those through to under up was were what when where which while who why will "
    "with would about across after all also any based between both but during each "
    "found given many single study total two use used using value values".split()
)
_GENERIC_DOMAIN = frozenset(
    "ai model models data center centers llm llms energy water carbon power time "
    "consumption usage system systems figure fig table paper report analysis "
    "query queries prompt prompts training inference year years average rate".split()
)
_YEAR_RE = re.compile(r"\b((?:19|20)\d{2})\b")
_FIG_REF_RE = re.compile(r"(?i)\bfig(?:ure)?\.?\s*(\d+(?:\.\d+)?)(?:\s*\([a-z0-9]+\)|[a-z])?\b")
_NUMBER_RE = re.compile(r"(?<![\w.])[+-]?\d[\d,]*(?:\.\d+)?%?")

# Visual cues indicating a question likely needs or benefits from chart/map inspection
_VISUAL_CUE_PATTERNS = (
    re.compile(r"(?i)\b(?:fig(?:ure)?\.?\s*\d+|(?:in|from|on|of|by|shown\s+in|depicted\s+in|according\s+to)\s+(?:the\s+|this\s+)?figure|chart|plot|plotted|graph|map|legend|panel|subplot|bar|curve|line|axis|diagram)\b"),
    re.compile(r"(?i)\b(?:across the years|over the .* period|as .* grow|eventually outperforms|longest-running|tallest|highest total annual|relationship between .* and .*)\b"),
    re.compile(r"(?i)\b(?:breakdown|visualiz|distinct .* categories .* legend)\b"),
)

# Pure non-visual attribution / executive / company-naming questions
_NONVISUAL_ATTRIBUTION_RE = re.compile(
    r"(?i)\b(?:remark by|chairman of which|ceo of which|who (?:said|stated|wrote|remarked|claimed)|"
    r"traces back to .* remark|attributed to which|author of|which company(?:'s)? (?:chairman|ceo|founder|executive)|"
    r"interview with)\b"
)

# Specific model / system / org / geographic entity extractor (generalized)
_HYPHEN_ENTITY_RE = re.compile(r"\b[A-Za-z][A-Za-z0-9]*(?:-[A-Za-z0-9]+)+\b")
_CAP_ENTITY_RE = re.compile(
    r"\b(?:[A-Z][a-z]+(?:\s+[A-Z][a-z]+){0,2}|[A-Z]{2,}[0-9]*[A-Za-z0-9]*)\b"
)
_ENTITY_IGNORE = frozenset(
    "the a an in on at for to of by with from as is are was were what which how when "
    "where why who true false according across between during over under per into onto "
    "among after before since until while because although however therefore thus "
    "more most less least total average mean median annual monthly daily global local "
    "single multi large small high low long short new old first second third four five "
    "six seven eight nine ten hundred thousand million billion percent percentage "
    "table figure section appendix results study analysis report data center centers "
    "model models system systems energy water carbon power electricity usage use "
    "consumption emissions inference training query queries token tokens batch size "
    "number factor ratio rate floor peak operational environmental impact".split()
)
_ORG_OR_PLACE_ENTITY_SET = frozenset(
    "google microsoft azure aws amazon meta facebook openai anthropic alphabet "
    "nvidia amd intel ibm deepseek openrouter chatgpt claude llama mixtral mamba "
    "blackmamba whisper roberta bert bloom qwen mistral gpt flan t5 transformer "
    "wisconsin virginia phoenix ontario illinois michigan indiana ohio minnesota "
    "new york pennsylvania quebec capella hivemind sciq".split()
)

# Canonical measurement families for compatibility / contradiction checking
_MEASURE_FAMILIES: dict[str, tuple[str, ...]] = {
    "wue": ("wue", "water use effectiveness", "l/kwh", "liters per kwh", "litres per kwh"),
    "pue": ("pue", "power usage effectiveness"),
    "consumptive_water": ("consumptive water", "consumptive use", "water consumption", "water consumed"),
    "water_withdrawal": ("water withdrawn", "water withdrawal", "water withdrawals"),
    "water_flow": ("water flow", "canal", "streamflow", "discharge"),
    "carbon_emissions": ("carbon emissions", "co2eq", "co2e", "co2", "greenhouse gas", "ghg", "carbon footprint"),
    "energy_use": ("energy use", "energy consumption", "energy footprint", "energy per", "wh", "kwh", "mwh", "joules"),
    "electricity_sales": ("electricity sales", "utility sales", "energy sales"),
    "power_draw": ("power draw", "watts", "tdp", "power consumption", "rated power"),
    "execution_time": ("execution time", "runtime", "duration", "latency", "longest-running", "wall-clock"),
    "throughput": ("throughput", "tokens per second", "samples per second", "speedup"),
    "capacity_growth": ("infrastructure capacity", "system capacity", "training capacity", "capacity increase"),
    "model_scaling": ("bleu", "model size", "parameters", "outperforms", "accuracy", "scaling"),
    "token_disclosure": ("token usage", "disclose", "disclosure", "transparency", "openrouter"),
    "media_articles": ("news articles", "media articles", "cited", "articles"),
    "project_status": ("project-status", "project status", "status categories", "planned and existing"),
    "eco_efficiency": ("eco-efficiency", "dea", "data envelopment analysis", "cross-efficiency"),
    "health_cost": ("health cost", "public health", "mortality", "air pollutants"),
}

# Pairs of mutually contradictory measurement families when one is requested and the other is the figure's primary topic
_INCOMPATIBLE_MEASURES: dict[str, frozenset[str]] = {
    "consumptive_water": frozenset({"water_flow", "health_cost", "execution_time", "media_articles"}),
    "wue": frozenset({"water_flow", "health_cost", "media_articles", "execution_time", "electricity_sales"}),
    "carbon_emissions": frozenset({"water_flow", "electricity_sales", "project_status", "media_articles"}),
    "execution_time": frozenset({"water_flow", "health_cost", "media_articles", "electricity_sales", "wue"}),
    "throughput": frozenset({"water_flow", "health_cost", "media_articles", "electricity_sales", "wue"}),
    "electricity_sales": frozenset({"water_flow", "health_cost", "media_articles", "execution_time", "wue"}),
    "media_articles": frozenset({"water_flow", "health_cost", "execution_time", "electricity_sales", "wue"}),
    "token_disclosure": frozenset({"water_flow", "health_cost", "electricity_sales", "wue"}),
}


def _norm_ws(text: str) -> str:
    return re.sub(r"\s+", " ", unicodedata.normalize("NFKC", text or "")).strip()


def _tokenize(text: str) -> list[str]:
    out = []
    for m in _TOKEN_RE.finditer(text.casefold()):
        tok = m.group(0)
        if tok not in _STOP and len(tok) > 1:
            out.append(tok)
    return out


def _distinctive_tokens(text: str) -> set[str]:
    return {t for t in _tokenize(text) if t not in _GENERIC_DOMAIN and not t.isdigit()}


def _detect_measures(text: str) -> list[str]:
    low = _norm_ws(text).casefold()
    found = []
    for fam, phrases in _MEASURE_FAMILIES.items():
        if any(p in low for p in phrases):
            found.append(fam)
    return found


def _extract_entities(text: str) -> list[str]:
    entities: list[str] = []
    seen: set[str] = set()
    # 1. Hyphenated identifiers (e.g., Flan-T5-base, Claude-3.7, A40-48, GPT-3, Yr1-Q1)
    # Ignore purely lowercase English compound adjectives/nouns (e.g., "language-model", "two-year").
    for m in _HYPHEN_ENTITY_RE.finditer(text):
        tok = m.group(0).strip()
        if tok.islower():
            continue
        # Strip adjectival suffixes like "GPT-3-based" -> "GPT-3"
        tok = re.sub(r"(?i)-(?:based|style|level|wide|only|type|dedicated|driven|powered|specific|related)$", "", tok)
        low = tok.casefold()
        if low in _ENTITY_IGNORE or low in {"two-year", "24-hour", "eco-efficiency", "project-status", "task-specific", "multi-purpose", "single-node", "fine-tuned", "open-source", "closed-source", "ai-dedicated", "per-query", "real-world", "high-level", "state-of-the-art", "well-known", "long-term", "short-term", "hardware-software", "longest-running", "en-de", "cross-lingual"}:
            continue
        if len(tok) >= 3 and low not in seen:
            seen.add(low)
            entities.append(tok)
    # 2. Proper nouns / known domain entities / acronyms
    for m in _CAP_ENTITY_RE.finditer(text):
        tok = _norm_ws(m.group(0))
        words = tok.split()
        # Strip leading stopwords like "In Wisconsin" -> "Wisconsin"
        while words and words[0].casefold() in _ENTITY_IGNORE:
            words.pop(0)
        while words and words[-1].casefold() in _ENTITY_IGNORE:
            words.pop()
        if not words:
            continue
        clean = " ".join(words)
        low = clean.casefold()
        if low in _ENTITY_IGNORE or len(clean) < 2:
            continue
        # Keep if known org/model/place, acronym (>=2 uppercase), or mid-sentence capitalized proper noun
        is_known = any(w.casefold() in _ORG_OR_PLACE_ENTITY_SET for w in words)
        is_acronym = clean.isupper() and len(clean) >= 2 and low not in {"ai", "ml", "it", "us", "uk"}
        is_mid_proper = m.start() > 0 and text[m.start() - 1] != "." and words[0][0].isupper() and low not in _ENTITY_IGNORE
        if (is_known or is_acronym or is_mid_proper) and low not in seen:
            seen.add(low)
            entities.append(clean)
    return entities[:12]


def _decompose_sub_requirements(question: str, entities: Sequence[str], measures: Sequence[str], years: Sequence[str]) -> list[str]:
    """Decompose a question into localized retrieval requirements while preserving original question."""
    reqs = [_norm_ws(question)]
    # Comparison / contrast splits ("instead of", "compared to", "more ... than", "versus", "vs.")
    for sep in (r"\binstead of\b", r"\bcompared to\b", r"\bversus\b", r"\bvs\.?\b", r"\bmore\b.+?\bthan\b"):
        parts = re.split(sep, question, maxsplit=1, flags=re.I)
        if len(parts) == 2:
            for part in parts:
                p = _norm_ws(part)
                if len(p) >= 18 and p not in reqs:
                    reqs.append(p)
    # Entity + measure focused requirement
    if entities and measures:
        focused = " ".join(list(entities[:3]) + [m.replace("_", " ") for m in measures[:2]] + list(years[:2]))
        focused = _norm_ws(focused)
        if focused and focused not in reqs:
            reqs.append(focused)
    return reqs[:4]


@dataclass(frozen=True)
class QuestionRequirements:
    question: str
    answer_unit: str
    answer_type: str
    entities: tuple[str, ...]
    measures: tuple[str, ...]
    canonical_unit: str | None
    years: tuple[str, ...]
    explicit_figure_refs: tuple[str, ...]
    visual_cues: tuple[str, ...]
    nonvisual_attribution: bool
    distinctive_terms: tuple[str, ...]
    sub_requirements: tuple[str, ...]

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


def extract_question_requirements(question: str, answer_unit: str = "") -> QuestionRequirements:
    q = _norm_ws(question)
    q_low = q.casefold()
    unit_raw = (answer_unit or "").strip()
    if unit_raw.casefold() in {"", "is_blank", "none", "unitless"}:
        unit_canon = None
    else:
        unit_canon = canonical_unit(unit_raw)

    # Answer type
    if q_low.startswith(("true or false", "was ", "is ", "are ", "does ", "do ", "did ", "can ")):
        ans_type = "boolean"
    elif re.search(r"(?i)\bhow many\b", q):
        ans_type = "count"
    elif re.search(r"(?i)\bwhich (?:company|organization|firm|person|author|executive|chairman)\b|\bwho\b", q):
        ans_type = "entity_attribution"
    elif re.search(r"(?i)\bwhich (?:year|month|model|gpu|region|state|country|batch size|category)\b", q):
        ans_type = "entity_selection"
    elif unit_canon is not None or re.search(r"(?i)\b(?:what percentage|by what factor|how much|what is the (?:average|total|floor|maximum|minimum|fraction|ratio))\b", q):
        ans_type = "numeric_scalar"
    else:
        ans_type = "general"

    entities = tuple(_extract_entities(q))
    measures = tuple(_detect_measures(q))
    years = tuple(sorted(set(_YEAR_RE.findall(q))))
    explicit_figs = tuple(sorted(set(_FIG_REF_RE.findall(q))))
    visual_cues = tuple(
        m.group(0)
        for pat in _VISUAL_CUE_PATTERNS
        for m in pat.finditer(q)
    )
    nonvisual_attr = bool(_NONVISUAL_ATTRIBUTION_RE.search(q)) and not visual_cues and not explicit_figs
    distinctive = tuple(sorted(_distinctive_tokens(q)))
    sub_reqs = tuple(_decompose_sub_requirements(q, entities, measures, years))

    return QuestionRequirements(
        question=q,
        answer_unit=unit_raw,
        answer_type=ans_type,
        entities=entities,
        measures=measures,
        canonical_unit=unit_canon,
        years=years,
        explicit_figure_refs=explicit_figs,
        visual_cues=visual_cues,
        nonvisual_attribution=nonvisual_attr,
        distinctive_terms=distinctive,
        sub_requirements=sub_reqs,
    )


def _split_prompt_snippets(prompt_text: str) -> list[tuple[str, str]]:
    """Extract (doc_id, snippet_text) pairs from a serialized native prompt."""
    snippets: list[tuple[str, str]] = []
    # Match chunks between [ref_id=DOC] and next --- or answer contract
    for m in re.finditer(r"\[ref_id=([A-Za-z0-9_-]+)\](.*?)(?=\n---|\n\nReturn STRICT JSON|\Z)", prompt_text, re.S):
        snippets.append((m.group(1), m.group(2)))
    return snippets


def _unit_present_in_text(unit_canon: str | None, text: str) -> bool:
    if not unit_canon:
        return True
    low = text.casefold()
    if unit_canon == "percent":
        return bool(re.search(r"(?i)%|\bpercent(?:age)?\b", text))
    if "co2" in unit_canon:
        return bool(re.search(r"(?i)co2|g\s*co2|carbon", text))
    if unit_canon == "wue":
        return bool(re.search(r"(?i)\bwue\b|l/kwh|liters?\s*/\s*kwh", text))
    if unit_canon == "multiplier":
        return bool(re.search(r"(?i)\b\d+(?:\.\d+)?\s*(?:x|×|times|fold)\b|\bfactor\b|\bpercent\b|%", text))
    if unit_canon == "seconds":
        return bool(re.search(r"(?i)\b(?:seconds?|secs?|s)\b", text))
    if unit_canon == "samples":
        return bool(re.search(r"(?i)\b(?:samples?|bsz|batch)\b", text))
    if unit_canon == "year":
        return bool(_YEAR_RE.search(text))
    return unit_canon in low


def _entity_in_text(entity: str, text_low: str) -> bool:
    e_low = entity.casefold()
    if e_low in text_low:
        return True
    # Try normalized hyphen/space variant (e.g., "Flan-T5-base" vs "Flan T5 base")
    alt = re.sub(r"[-_]", " ", e_low)
    if alt in text_low:
        return True
    # Stem plural ("Evolved Transformers" -> "Evolved Transformer")
    if e_low.endswith("s") and len(e_low) > 5 and e_low[:-1] in text_low:
        return True
    return False


@dataclass
class VisualNeedDecision:
    should_retrieve: bool
    need_level: str
    reasons: list[str]
    cited_figures_in_prompt: dict[str, set[str]]
    doc_prompt_scores: dict[str, float]
    text_resolution_audit: dict[str, Any]

    def as_dict(self) -> dict[str, Any]:
        return {
            "should_retrieve": self.should_retrieve,
            "need_level": self.need_level,
            "reasons": self.reasons,
            "cited_figures_in_prompt": {k: sorted(v) for k, v in self.cited_figures_in_prompt.items()},
            "doc_prompt_scores": {k: round(v, 4) for k, v in self.doc_prompt_scores.items()},
            "text_resolution_audit": self.text_resolution_audit,
        }


def assess_visual_need(
    requirements: QuestionRequirements,
    prompt_text: str,
) -> VisualNeedDecision:
    """Assess whether visual retrieval can contribute to unresolved or visual requirements."""
    norm_prompt = unicodedata.normalize("NFKC", prompt_text)
    snippets = _split_prompt_snippets(norm_prompt)
    q_dist = set(requirements.distinctive_terms)
    q_toks = set(_tokenize(requirements.question))
    doc_scores: dict[str, float] = {}
    doc_cited_candidates: list[tuple[str, str, float]] = []  # (doc_id, fig_num, local_strength)

    doc_strong_text: dict[str, int] = {}
    doc_strong_table: dict[str, int] = {}
    entity_covered_in_text = False
    value_and_unit_covered = False

    has_verified_vector_figure = "values measured from PDF vector bar geometry" in norm_prompt
    key_entities = [e for e in requirements.entities if e.casefold() not in _GENERIC_DOMAIN]
    strict_entities = [
        e for e in key_entities
        if ("-" in e or e.casefold() in _ORG_OR_PLACE_ENTITY_SET)
        and e.casefold() not in {"ai", "llm", "nlp", "gpu", "cpu"}
    ]

    for doc_id, snip in snippets:
        snip_low = snip.casefold()
        snip_toks = set(_tokenize(snip))
        dist_overlap = q_dist & snip_toks
        tok_overlap = q_toks & snip_toks
        ent_hits = [e for e in key_entities if _entity_in_text(e, snip_low)]
        meas_hits = [m for m in requirements.measures if any(p in snip_low for p in _MEASURE_FAMILIES[m])]
        year_hits = [y for y in requirements.years if y in snip_low]

        s_score = (
            3.0 * len(ent_hits)
            + 2.0 * len(meas_hits)
            + 1.5 * len(dist_overlap)
            + 0.4 * len(tok_overlap)
            + 1.0 * len(year_hits)
        )
        if s_score > doc_scores.get(doc_id, 0.0):
            doc_scores[doc_id] = s_score

        # Inspect sentence-level figure citations with strict requirement alignment
        if _FIG_REF_RE.search(snip):
            for sent in re.split(r"(?<=[.!?])\s+|\n", snip):
                s_figs = list(_FIG_REF_RE.finditer(sent))
                if not s_figs:
                    continue
                s_low = sent.casefold()
                s_dist = q_dist & set(_tokenize(s_low))
                s_ent = [e for e in key_entities if _entity_in_text(e, s_low)]
                s_strict = [e for e in strict_entities if _entity_in_text(e, s_low)]
                s_meas = [mf for mf in requirements.measures if any(p in s_low for p in _MEASURE_FAMILIES[mf])]
                # Require genuine sentence-level topic match (never just 1 generic measure word!)
                strong_match = (
                    (len(s_dist) >= 2 and (bool(s_meas) or bool(s_ent) or len(s_dist) >= 3))
                    or (bool(s_strict) and (len(s_dist) >= 1 or bool(s_meas)))
                )
                if strong_match:
                    strength = 2.0 * len(s_strict) + 1.5 * len(s_ent) + 1.0 * len(s_dist) + 1.0 * len(s_meas)
                    for m in s_figs:
                        doc_cited_candidates.append((doc_id, m.group(1), strength))

        # Assess whether non-figure prose or a table ALREADY directly resolves the question
        is_table_snip = bool(re.search(r"(?i)\btable\s+\d+|\|.*\|", snip))
        all_strict_ent = all(_entity_in_text(e, snip_low) for e in strict_entities)
        all_key_ent = (not key_entities) or (len(ent_hits) >= max(1, math.ceil(0.6 * len(key_entities))))
        year_ok = (not requirements.years) or bool(year_hits)
        meas_ok = (not requirements.measures) or bool(meas_hits)

        if all_strict_ent and all_key_ent and year_ok and meas_ok:
            entity_covered_in_text = True
            has_num = bool(_NUMBER_RE.search(snip))
            unit_ok = _unit_present_in_text(requirements.canonical_unit, snip)
            if requirements.answer_type == "numeric_scalar":
                # Table snippet: table header carries measure/unit, row carries entity + value
                if is_table_snip and has_num and unit_ok and (len(dist_overlap) >= 2 or len(strict_entities) >= 1):
                    # Ensure a line/row actually pairs a key entity (if any) with a number, without citing a figure
                    for line in snip.splitlines():
                        l_low = line.casefold()
                        if _FIG_REF_RE.search(line):
                            continue
                        if (not strict_entities or any(_entity_in_text(e, l_low) for e in strict_entities)) and _NUMBER_RE.search(line):
                            value_and_unit_covered = True
                            doc_strong_table[doc_id] = doc_strong_table.get(doc_id, 0) + 1
                            break
                elif has_num and unit_ok and (len(dist_overlap) >= 2 or len(ent_hits) >= 1):
                    for line in re.split(r"(?<=[.!?])\s+|\n", snip):
                        if _FIG_REF_RE.search(line):
                            continue
                        l_low = line.casefold()
                        l_ent = (not strict_entities) or all(_entity_in_text(e, l_low) for e in strict_entities)
                        l_meas = (not requirements.measures) or any(
                            p in l_low for m in requirements.measures for p in _MEASURE_FAMILIES[m]
                        )
                        l_year = (not requirements.years) or any(y in l_low for y in requirements.years)
                        if l_ent and l_meas and l_year and _NUMBER_RE.search(line) and _unit_present_in_text(requirements.canonical_unit, line):
                            value_and_unit_covered = True
                            doc_strong_text[doc_id] = doc_strong_text.get(doc_id, 0) + 1
                            break
            elif requirements.answer_type in {"entity_attribution", "entity_selection", "count"}:
                if len(dist_overlap) >= 2 and not _FIG_REF_RE.search(snip):
                    doc_strong_text[doc_id] = doc_strong_text.get(doc_id, 0) + 1
            elif requirements.answer_type == "boolean":
                if len(dist_overlap) >= 3 and not _FIG_REF_RE.search(snip):
                    doc_strong_text[doc_id] = doc_strong_text.get(doc_id, 0) + 1

    # Retain figure citations from top-relevant documents (within 65% of top doc score)
    max_doc = max(doc_scores.values(), default=0.0)
    cited_figs: dict[str, set[str]] = {}
    cited_fig_strength: dict[tuple[str, str], float] = {}
    for doc_id, fnum, strength in doc_cited_candidates:
        if max_doc <= 0 or doc_scores.get(doc_id, 0.0) >= 0.65 * max_doc:
            cited_figs.setdefault(doc_id, set()).add(fnum)
            key = (doc_id, fnum)
            if strength > cited_fig_strength.get(key, 0.0):
                cited_fig_strength[key] = strength

    top_docs = {d for d, s in doc_scores.items() if max_doc > 0 and s >= 0.72 * max_doc}
    top_strong_text = sum(doc_strong_text.get(d, 0) for d in top_docs)
    top_strong_table = sum(doc_strong_table.get(d, 0) for d in top_docs)
    top_cited_figs = {d: v for d, v in cited_figs.items() if d in top_docs}

    audit = {
        "has_verified_vector_figure": has_verified_vector_figure,
        "strong_text_hits": sum(doc_strong_text.values()),
        "strong_table_hits": sum(doc_strong_table.values()),
        "top_doc_strong_text_hits": top_strong_text,
        "top_doc_strong_table_hits": top_strong_table,
        "explicit_figure_hint_hits": sum(len(v) for v in cited_figs.values()),
        "entity_covered_in_text": entity_covered_in_text,
        "value_and_unit_covered": value_and_unit_covered,
    }

    # Decision policy (generalizable, zero QID hard-coding):
    # Rule 1: Pure attribution / executive-company / biographical question without visual cue
    if requirements.nonvisual_attribution or (
        requirements.answer_type == "entity_attribution" and not requirements.visual_cues and not requirements.explicit_figure_refs
    ):
        return VisualNeedDecision(
            should_retrieve=False,
            need_level="low_nonvisual_attribution",
            reasons=["Question requests a non-visual attribution/company/person fact with no visual cue."],
            cited_figures_in_prompt=cited_figs,
            doc_prompt_scores=doc_scores,
            text_resolution_audit=audit,
        )

    # Rule 2: Explicit figure reference or explicit visual cue in the question
    if requirements.explicit_figure_refs or requirements.visual_cues:
        return VisualNeedDecision(
            should_retrieve=True,
            need_level="explicit_visual",
            reasons=[
                f"Explicit visual cue(s) in question: {list(requirements.explicit_figure_refs) + list(requirements.visual_cues[:3])}"
            ],
            cited_figures_in_prompt=cited_figs,
            doc_prompt_scores=doc_scores,
            text_resolution_audit=audit,
        )

    # Rule 3: Top-relevant document ALREADY resolves the requirement directly via table or non-figure prose
    if (top_strong_table > 0 or (top_strong_text > 0 and not top_cited_figs)) and (
        requirements.answer_type != "numeric_scalar" or value_and_unit_covered
    ):
        return VisualNeedDecision(
            should_retrieve=False,
            need_level="low_text_already_resolved",
            reasons=["Top-relevant retrieved text/table directly matches required entities, measure, scope, and unit without requiring a figure."],
            cited_figures_in_prompt=cited_figs,
            doc_prompt_scores=doc_scores,
            text_resolution_audit=audit,
        )

    # Rule 4: Top-relevant passage explicitly cites a figure in the same sentence matching the question
    if top_cited_figs:
        return VisualNeedDecision(
            should_retrieve=True,
            need_level="corroborate_cited_figure",
            reasons=[f"Top-relevant retrieved passage explicitly cites figure(s): { {k: sorted(v) for k, v in top_cited_figs.items()} }"],
            cited_figures_in_prompt=cited_figs,
            doc_prompt_scores=doc_scores,
            text_resolution_audit=audit,
        )

    # Rule 5: Unresolved quantitative / comparison / boolean requirement (not yet resolved by direct non-figure text/table)
    if (
        requirements.answer_type in {"numeric_scalar", "count", "boolean", "entity_selection"}
        and top_strong_text == 0
        and top_strong_table == 0
    ):
        return VisualNeedDecision(
            should_retrieve=True,
            need_level="unresolved_requirement",
            reasons=[
                f"Requirement ({requirements.answer_type}) is not directly resolved in non-figure retrieved text/tables; checking bounded figure candidates."
            ],
            cited_figures_in_prompt=cited_figs,
            doc_prompt_scores=doc_scores,
            text_resolution_audit=audit,
        )

    return VisualNeedDecision(
        should_retrieve=False,
        need_level="low_no_visual_need",
        reasons=["No unresolved visual requirement detected."],
        cited_figures_in_prompt=cited_figs,
        doc_prompt_scores=doc_scores,
        text_resolution_audit=audit,
    )


class DenseFigureScorer:
    """Offline dense cosine scorer reusing local BAAI/bge-small-en-v1.5 weights."""

    MODEL_SUBPATH = "data/phase2/models/hub/models--BAAI--bge-small-en-v1.5/snapshots/5c38ec7c405ec4b44b94cc5a9bb96e735b38267a"

    def __init__(self, root: Path, cache_path: Path | None = None, device: str = "cpu"):
        self.root = Path(root)
        self.model_dir = self.root / self.MODEL_SUBPATH
        self.cache_path = cache_path
        self.device = device
        self._tokenizer = None
        self._model = None
        self._fig_vecs: dict[str, np.ndarray] = {}
        self._load_cache()

    def _load_cache(self) -> None:
        if self.cache_path and self.cache_path.is_file():
            data = np.load(self.cache_path, allow_pickle=False)
            ids = data["figure_ids"].tolist()
            vecs = data["vectors"]
            self._fig_vecs = {fid: vecs[i] for i, fid in enumerate(ids)}

    def _save_cache(self) -> None:
        if self.cache_path and self._fig_vecs:
            self.cache_path.parent.mkdir(parents=True, exist_ok=True)
            ids = sorted(self._fig_vecs)
            vecs = np.stack([self._fig_vecs[k] for k in ids], axis=0).astype(np.float32)
            np.savez_compressed(self.cache_path, figure_ids=np.array(ids), vectors=vecs)

    def _ensure_model(self) -> None:
        if self._model is not None:
            return
        import torch
        from transformers import AutoModel, AutoTokenizer

        self._tokenizer = AutoTokenizer.from_pretrained(str(self.model_dir), local_files_only=True)
        self._model = AutoModel.from_pretrained(str(self.model_dir), local_files_only=True)
        self._model.to(self.device)
        self._model.eval()

    def encode(self, texts: Sequence[str], batch_size: int = 32) -> np.ndarray:
        if not texts:
            return np.zeros((0, 384), dtype=np.float32)
        import torch

        if self.device == "cpu":
            torch.set_num_threads(min(8, max(1, torch.get_num_threads())))
        self._ensure_model()
        out = []
        with torch.no_grad():
            for i in range(0, len(texts), batch_size):
                batch = list(texts[i:i + batch_size])
                enc = self._tokenizer(
                    batch, padding=True, truncation=True, max_length=192, return_tensors="pt"
                ).to(self.device)
                hidden = self._model(**enc).last_hidden_state[:, 0]
                norm = torch.nn.functional.normalize(hidden, p=2, dim=-1)
                out.append(norm.cpu().numpy().astype(np.float32))
        return np.concatenate(out, axis=0)

    def ensure_figure_embeddings(self, figures: Sequence[Mapping[str, Any]]) -> None:
        missing = [f for f in figures if f["figure_id"] not in self._fig_vecs]
        if not missing:
            return
        texts = [searchable_text(f)[:1800] for f in missing]
        vecs = self.encode(texts)
        for f, v in zip(missing, vecs):
            self._fig_vecs[f["figure_id"]] = v
        self._save_cache()

    def score_candidates(
        self,
        queries: Sequence[str],
        figures: Sequence[Mapping[str, Any]],
    ) -> list[tuple[float, float]]:
        """Return (full_query_cos, max_subreq_cos) per candidate figure."""
        if not figures or not queries:
            return [(0.0, 0.0) for _ in figures]
        self.ensure_figure_embeddings(figures)
        q_vecs = self.encode([f"Represent this sentence for searching relevant passages: {q}" for q in queries])
        f_mat = np.stack([self._fig_vecs[f["figure_id"]] for f in figures], axis=0)
        sims = f_mat @ q_vecs.T  # shape (N_fig, N_q)
        results = []
        for row in sims:
            full_s = float(max(0.0, row[0]))
            max_sub = float(max(0.0, np.max(row)))
            results.append((full_s, max_sub))
        return results


def _bm25_scores(queries: Sequence[str], docs: Sequence[str]) -> list[tuple[float, float]]:
    """Compute BM25 scores for (full_query, max_sub_requirement) over candidate texts."""
    if not docs or not queries:
        return [(0.0, 0.0) for _ in docs]
    tokenized_docs = [_tokenize(d) for d in docs]
    n_docs = len(tokenized_docs)
    avgdl = sum(len(d) for d in tokenized_docs) / max(1, n_docs)
    df: dict[str, int] = {}
    for d in tokenized_docs:
        for t in set(d):
            df[t] = df.get(t, 0) + 1

    k1, b = 1.5, 0.75

    def _score_one(q_text: str) -> list[float]:
        q_toks = _tokenize(q_text)
        if not q_toks:
            return [0.0] * n_docs
        scores = []
        for d in tokenized_docs:
            if not d:
                scores.append(0.0)
                continue
            tf: dict[str, int] = {}
            for t in d:
                tf[t] = tf.get(t, 0) + 1
            dl = len(d)
            s = 0.0
            for qt in q_toks:
                f = tf.get(qt, 0)
                if f == 0:
                    continue
                idf = math.log(1.0 + (n_docs - df.get(qt, 0) + 0.5) / (df.get(qt, 0) + 0.5))
                s += idf * (f * (k1 + 1.0)) / (f + k1 * (1.0 - b + b * dl / max(1.0, avgdl)))
            scores.append(s)
        return scores

    per_q = [_score_one(q) for q in queries]
    out = []
    for i in range(n_docs):
        full_s = per_q[0][i]
        max_s = max(row[i] for row in per_q)
        out.append((full_s, max_s))
    return out


def check_candidate_compatibility(
    fig: Mapping[str, Any],
    requirements: QuestionRequirements,
    cited_in_prompt: bool,
    doc_prompt_text: str = "",
) -> dict[str, Any]:
    """Evaluate requirement compatibility and explicit contradictions for one figure candidate.

    Does NOT treat missing keywords or missing metadata as proof of irrelevance;
    only rejects explicit contradictions or complete lack of requirement grounding.
    """
    se = fig["source_evidence"]
    gm = fig["generated_metadata"]
    caption = se.get("caption") or ""
    refs_text = " ".join(p["text"] for p in se.get("explicit_reference_passages") or [])
    native_text = se.get("native_pdf_text") or ""
    nearby_text = se.get("nearby_source_context") or ""
    sec_title = se.get("section_title") or ""
    doc_title = se.get("document_title") or ""
    ocr_text = (gm.get("cached_ocr") or {}).get("ocr_text") or ""

    core_text = _norm_ws(" ".join([caption, refs_text, native_text, ocr_text]))
    full_text = _norm_ws(" ".join([doc_title, sec_title, core_text, nearby_text]))
    core_low = core_text.casefold()
    full_low = full_text.casefold()

    contradictions: list[str] = []

    # 1. Explicit figure number contradiction (if question explicitly named e.g. "Figure 4")
    if requirements.explicit_figure_refs and fig.get("figure_number"):
        if fig["figure_number"] not in requirements.explicit_figure_refs:
            contradictions.append(
                f"explicit_figure_number_mismatch:question={requirements.explicit_figure_refs},candidate={fig['figure_number']}"
            )

    # 2. Temporal / year scope contradiction
    # If the question names specific year(s) (e.g., 2024) and the figure's core text
    # explicitly names ONLY non-overlapping year(s) (e.g., 2019), flag explicit contradiction.
    fig_years = set(_YEAR_RE.findall(core_text))
    if requirements.years and fig_years:
        q_years = set(requirements.years)
        if not (q_years & fig_years):
            # Allow multi-year ranges like "2005-2024" or "since 2005" when target year is inside range
            q_ints = [int(y) for y in q_years]
            f_ints = [int(y) for y in fig_years]
            in_span = len(f_ints) >= 2 and any(min(f_ints) <= qy <= max(f_ints) for qy in q_ints)
            if not in_span:
                contradictions.append(f"temporal_scope_contradiction:question={sorted(q_years)},figure={sorted(fig_years)}")

    # 3. Entity support & explicit entity contradiction
    key_entities = [e for e in requirements.entities if e.casefold() not in _GENERIC_DOMAIN]
    entity_hits = [e for e in key_entities if _entity_in_text(e, full_low)]
    # Check specific versioned/hyphenated model or organization entities (e.g., Flan-T5-base, Google)
    strict_entities = [
        e for e in key_entities
        if ("-" in e or e.casefold() in _ORG_OR_PLACE_ENTITY_SET)
        and e.casefold() not in {"ai", "llm", "nlp", "gpu", "cpu"}
    ]
    missing_strict = [e for e in strict_entities if not _entity_in_text(e, full_low)]
    # Check if the figure explicitly names a DIFFERENT specific competing entity in its core text
    fig_entities = (gm.get("derived_tags") or {}).get("entities") or []
    fig_specific = [
        fe for fe in fig_entities
        if (("-" in fe) or any(w.casefold() in _ORG_OR_PLACE_ENTITY_SET for w in fe.split()))
        and not any(_entity_in_text(ke, fe.casefold()) or _entity_in_text(fe, ke.casefold()) for ke in key_entities)
    ]
    if missing_strict:
        # Never treat missing keywords/metadata alone as proof of irrelevance:
        # reject only when (a) a required organization/model/place is absent from the
        # document's retrieved context altogether, OR (b) the figure explicitly names
        # a competing specific entity (e.g., Bloom-7b1 vs Flan-T5-base) without naming
        # the requested entity.
        doc_low = doc_prompt_text.casefold()
        org_or_model_missing = [
            e for e in missing_strict
            if e.casefold() in _ORG_OR_PLACE_ENTITY_SET
            or (("-" in e) and not re.fullmatch(r"[A-Za-z]\d{1,3}-\d{1,3}", e))
        ]
        doc_missing = [e for e in org_or_model_missing if not _entity_in_text(e, doc_low)]
        if doc_missing:
            contradictions.append(f"entity_mismatch:missing_in_doc={doc_missing},figure_entities={fig_specific[:4]}")
        elif core_text and fig_specific and org_or_model_missing and not cited_in_prompt:
            # Explicit competing-entity conflict only when the figure names another model/org
            # and does not share ANY entity from the question
            if not entity_hits:
                contradictions.append(f"figure_entity_conflict:missing={org_or_model_missing},figure_entities={fig_specific[:4]}")

    # 4. Measure / metric contradiction
    fig_core_measures = _detect_measures(core_text)
    fig_full_measures = _detect_measures(full_text)
    measure_hits = [m for m in requirements.measures if m in fig_full_measures]
    if requirements.measures and fig_core_measures and not measure_hits:
        for req_m in requirements.measures:
            incompat = _INCOMPATIBLE_MEASURES.get(req_m, frozenset())
            if incompat & set(fig_core_measures):
                contradictions.append(
                    f"measure_contradiction:question={req_m},figure={fig_core_measures}"
                )
                break

    # 5. Distinctive token overlap (checked across enriched source + nearby context)
    q_dist = set(requirements.distinctive_terms)
    fig_toks = set(_tokenize(full_text))
    dist_overlap = sorted(q_dist & fig_toks)
    cap_toks = set(_tokenize(core_text))
    core_overlap = sorted(q_dist & cap_toks)

    # Uncaptioned raster figures (caption=="" and native_pdf_text=="") are NOT rejected
    # solely for missing metadata if their nearby/document context aligns with the question.
    is_uncaptioned_raster = (fig.get("source_kind") == "raster_embedded" and not caption and not native_text)

    has_grounding = bool(
        cited_in_prompt
        or (len(entity_hits) >= 1 and (len(measure_hits) >= 1 or len(dist_overlap) >= 1))
        or (len(measure_hits) >= 1 and len(dist_overlap) >= 2)
        or len(core_overlap) >= 2
        or (is_uncaptioned_raster and (len(entity_hits) >= 1 or len(dist_overlap) >= 2))
    )

    return {
        "compatible": not contradictions and has_grounding,
        "contradictions": contradictions,
        "has_grounding": has_grounding,
        "is_uncaptioned_raster": is_uncaptioned_raster,
        "entity_hits": entity_hits,
        "measure_hits": measure_hits,
        "distinctive_overlap": dist_overlap,
        "core_overlap": core_overlap,
    }


def rank_rafr_candidates(
    body: Mapping[str, Any],
    node_ids: Iterable[str],
    root: Path,
    inventory: Mapping[str, Any],
    *,
    answer_unit: str = "",
    limit: int = 5,
    fts_db_path: Path | None = None,
    dense_scorer: DenseFigureScorer | None = None,
    force_retrieve: bool = False,
    min_score: float = 0.22,
) -> dict[str, Any]:
    """Requirement-aware figure candidate retrieval and ranking over visible documents.

    Preserves the native request untouched. Never reads gold labels.
    """
    root = Path(root)
    prompt_text = body["messages"][1]["content"]
    q_match = QUESTION_RE.search(prompt_text)
    if not q_match:
        raise ValueError("Missing native question in request body")
    question = q_match.group(1).strip()

    if not answer_unit:
        u_match = UNIT_RE.search(prompt_text)
        if u_match:
            answer_unit = u_match.group(1).strip()

    requirements = extract_question_requirements(question, answer_unit)
    need = assess_visual_need(requirements, prompt_text)

    if not need.should_retrieve and not force_retrieve:
        return {
            "triggered": False,
            "question": question,
            "requirements": requirements.as_dict(),
            "visual_need": need.as_dict(),
            "candidate_pool_size": 0,
            "candidates": [],
            "rejected_candidates": [],
        }

    visible_docs = sorted(set(REF_ID.findall(prompt_text)))
    if fts_db_path is None:
        default_fts = root / "outputs/research/stage8d_hybrid_evidence/offline_run_20261121_v13/authenticated_kohaku_nodes_fts5.sqlite"
        fts_db_path = default_fts if default_fts.is_file() else None
    true_pages = resolve_visible_physical_pages(node_ids, fts_db_path)

    # Aggregate prompt text per visible doc for document-context checks
    doc_prompt_map: dict[str, str] = {}
    for doc_id, snip in _split_prompt_snippets(prompt_text):
        doc_prompt_map[doc_id] = (doc_prompt_map.get(doc_id, "") + "\n" + snip).strip()

    # Candidate pool: ALL authenticated inventory figures from visible documents
    visible_set = set(visible_docs)
    pool = [f for f in inventory.get("figures", []) if f["document_id"] in visible_set]
    if not pool:
        return {
            "triggered": True,
            "question": question,
            "requirements": requirements.as_dict(),
            "visual_need": need.as_dict(),
            "candidate_pool_size": 0,
            "candidates": [],
            "rejected_candidates": [],
        }

    queries = list(requirements.sub_requirements)
    texts = [searchable_text(f) for f in pool]
    # Primary figure text (caption + explicit-ref passages + native PDF text + cached OCR)
    # separated from broader nearby page prose so sibling figures do not bleed into each other.
    primary_texts = [
        _norm_ws(" ".join([
            f.get("figure") or "",
            f["source_evidence"].get("caption") or "",
            f["source_evidence"].get("caption") or "",  # 2x weight on original caption
            " ".join(p["text"] for p in f["source_evidence"].get("explicit_reference_passages") or []),
            f["source_evidence"].get("native_pdf_text") or "",
            (f["generated_metadata"].get("cached_ocr") or {}).get("ocr_text") or "",
        ]))
        for f in pool
    ]

    # Signal 1: Field-weighted Lexical BM25 over primary figure fields + full enriched context
    bm25_full_raw = _bm25_scores(queries, texts)
    bm25_prim_raw = _bm25_scores(queries, primary_texts)
    bm25_combined = []
    for (fa, fb), (pa, pb), f in zip(bm25_full_raw, bm25_prim_raw, pool):
        full_s = 0.6 * fa + 0.4 * fb
        prim_s = 0.6 * pa + 0.4 * pb
        # For uncaptioned raster figures (no caption/native text), rely cleanly on full enriched context
        has_primary = bool((f["source_evidence"].get("caption") or "").strip() or (f["source_evidence"].get("native_pdf_text") or "").strip())
        bm25_combined.append((0.70 * prim_s + 0.30 * full_s) if has_primary else full_s)
    bm25_max = max(bm25_combined) if bm25_combined else 0.0
    bm25_denom = max(bm25_max, 6.0)
    bm25_norm = [min(1.0, s / bm25_denom) for s in bm25_combined]

    # Signal 2: Dense similarity (local BGE-small) over context-enriched figure records
    if dense_scorer is not None:
        dense_raw = dense_scorer.score_candidates(queries, pool)
        dense_combined = [0.6 * a + 0.4 * b for a, b in dense_raw]
        # Rescale cosine similarity in [0.45, 0.90] -> [0, 1]
        dense_norm = [max(0.0, min(1.0, (s - 0.45) / 0.40)) for s in dense_combined]
    else:
        dense_raw = [(0.0, 0.0) for _ in pool]
        dense_norm = list(bm25_norm)

    max_doc_score = max(need.doc_prompt_scores.values()) if need.doc_prompt_scores else 1.0
    max_doc_score = max(max_doc_score, 4.0)

    admitted: list[dict[str, Any]] = []
    rejected: list[dict[str, Any]] = []

    for idx, fig in enumerate(pool):
        doc_id = fig["document_id"]
        fnum = fig.get("figure_number")
        page_no = int(fig["page"])
        doc_cited_nums = need.cited_figures_in_prompt.get(doc_id, set())
        cited_in_prompt = bool(fnum and fnum in doc_cited_nums)

        # Signal 3: Explicit reference signal (same document namespace ONLY)
        if fnum and fnum in requirements.explicit_figure_refs:
            explicit_ref_score = 1.0
        elif cited_in_prompt:
            explicit_ref_score = 0.85
        else:
            ref_passages_text = " ".join(p["text"] for p in fig["source_evidence"].get("explicit_reference_passages") or [])
            ref_overlap = set(requirements.distinctive_terms) & set(_tokenize(ref_passages_text))
            ref_ent = [e for e in requirements.entities if _entity_in_text(e, ref_passages_text.casefold())]
            if len(ref_overlap) >= 2 or ref_ent:
                explicit_ref_score = 0.35
            else:
                explicit_ref_score = 0.0

        # Signal 4: Document context + physical page proximity signal
        doc_rel = min(1.0, need.doc_prompt_scores.get(doc_id, 0.0) / max_doc_score)
        doc_pages = true_pages.get(doc_id, set())
        if page_no in doc_pages:
            page_prox = 1.0
        elif any(abs(page_no - p) <= 1 for p in doc_pages):
            page_prox = 0.65
        else:
            page_prox = 0.25
        doc_context_score = 0.65 * doc_rel + 0.35 * page_prox

        # Compatibility & contradiction analysis
        compat = check_candidate_compatibility(
            fig, requirements, cited_in_prompt=cited_in_prompt, doc_prompt_text=doc_prompt_map.get(doc_id, "")
        )

        # Bounded linear fusion
        raw_score = (
            0.35 * bm25_norm[idx]
            + 0.30 * dense_norm[idx]
            + 0.20 * explicit_ref_score
            + 0.15 * doc_context_score
        )
        # Small bounded bonus for entity + measure alignment (capped at 1.0)
        align_bonus = min(0.10, 0.05 * len(compat["entity_hits"]) + 0.05 * len(compat["measure_hits"]))
        total_score = round(min(1.0, raw_score + align_bonus), 4)

        entry = {
            "figure_id": fig["figure_id"],
            "document_id": doc_id,
            "source_sha256": fig["source_sha256"],
            "page": page_no,
            "figure": fig["figure"],
            "figure_number": fnum,
            "xref": fig.get("xref"),
            "region": list(fig["region"]),
            "source_kind": fig.get("source_kind"),
            "caption": fig["source_evidence"].get("caption") or "",
            "section_title": fig["source_evidence"].get("section_title") or "",
            "score": total_score,
            "signals": {
                "lexical_bm25": round(bm25_norm[idx], 4),
                "lexical_bm25_raw": round(bm25_combined[idx], 4),
                "dense_sim": round(dense_norm[idx], 4),
                "dense_cos_raw": round(dense_raw[idx][0], 4),
                "explicit_ref": round(explicit_ref_score, 4),
                "doc_context": round(doc_context_score, 4),
                "align_bonus": round(align_bonus, 4),
            },
            "compatibility": compat,
        }

        if compat["compatible"] and total_score >= min_score:
            admitted.append(entry)
        else:
            if not compat["contradictions"] and total_score < min_score:
                entry["rejection_reason"] = f"below_min_score:{total_score}<{min_score}"
            elif compat["contradictions"]:
                entry["rejection_reason"] = ";".join(compat["contradictions"])
            else:
                entry["rejection_reason"] = "insufficient_requirement_grounding"
            rejected.append(entry)

    admitted.sort(key=lambda x: (-x["score"], x["document_id"], x["page"], x["figure_id"]))
    rejected.sort(key=lambda x: (-x["score"], x["document_id"], x["page"], x["figure_id"]))

    return {
        "triggered": True,
        "question": question,
        "requirements": requirements.as_dict(),
        "visual_need": need.as_dict(),
        "candidate_pool_size": len(pool),
        "candidates": admitted[:limit],
        "rejected_candidates": rejected[:limit],
    }
