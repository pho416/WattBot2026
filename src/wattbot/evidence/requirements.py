"""Question requirements used by the historical CP recovery selector.

Ported without behavioral changes from the RAFR requirements extractor.
"""
import re
import unicodedata
from dataclasses import asdict, dataclass
from typing import Any, Sequence

from wattbot.visual.figure_evidence import canonical_unit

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


