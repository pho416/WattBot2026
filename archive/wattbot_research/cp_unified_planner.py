"""Unified role-aware planner (EviRAG retrieval.rs roles integrated into WattBot's P0 planner; ONE planner call).

The P0 contract (1-3 concise decomposition queries for passages, tables and figures) is kept verbatim and extended with the four EviRAG
retrieval roles (evirag-bench@1ee7e4ab src/retrieval.rs ROLES: precision "direct empirical support", recall "all relevant studies and
reviews", skeptic "null results, criticism, and contradictory findings", counterfactual "alternative explanations, populations, and minority
positions"). Role queries must stay grounded in the question's entities, measured quantity, conditions, unit and scope.

Output: {"queries": [...], "precision": "...", "recall": "...", "skeptic": "...", "counterfactual": "..."}. Parsing never raises:
decomposition queries fall back to the P0 array rules (then to [question]); an empty role query falls back to the question (upstream
behaviour), and is then de-duplicated away. The decomposition queries are what live P1 repair inspects, exactly as for P0.
"""
from __future__ import annotations

import json
import re

from wattbot_research.cp_p0_contract import PLANNER_SYSTEM_PROMPT, MAX_QUERIES

ROLES = (('precision', 3, 'direct empirical support'),
         ('recall', 5, 'all relevant studies and reviews'),
         ('skeptic', 4, 'null results, criticism, and contradictory findings'),
         ('counterfactual', 3, 'alternative explanations, populations, and minority positions'))
ROLE_DEPTH = {name: budget for name, budget, _ in ROLES}

UNIFIED_PLANNER_SYSTEM = (
    PLANNER_SYSTEM_PROMPT.replace('Return ONLY a JSON array of 1 to 3 short query strings.', '').strip() + ' '
    'In addition, for each of four evidence-seeking roles write one short scientific search query about the question: '
    + '; '.join(f'{name}: {aim}' for name, _, aim in ROLES) + '. '
    'Every query must stay grounded in the question: keep its specific entities (systems, models, organizations, documents), the measured '
    'quantity, experimental conditions, time period, unit and scope; the roles change what evidence is sought, not the subject. '
    'Return ONLY a JSON object: {"queries": [1 to 3 short decomposition query strings], "precision": "...", "recall": "...", '
    '"skeptic": "...", "counterfactual": "..."}')


def build_unified_planner_request(model_id: str, question: str) -> dict:
    return {'model': model_id, 'temperature': 0.0, 'max_tokens': 1000, 'reasoning': {'enabled': False},   # reasoning would truncate the JSON
            'messages': [{'role': 'system', 'content': UNIFIED_PLANNER_SYSTEM}, {'role': 'user', 'content': question}]}


def parse_unified_planner(content: str, question: str) -> dict:
    text = (content or '').strip()
    data = None
    m = re.search(r'\{.*\}', text, re.S)
    if m:
        try:
            data = json.loads(m.group(0))
        except ValueError:
            data = None
    if data is None and '"queries"' in text:                    # salvage a truncated object field by field
        data = {k: v for k, v in re.findall(r'"(precision|recall|skeptic|counterfactual)"\s*:\s*"((?:[^"\\]|\\.)*)"', text)}
        mq = re.search(r'"queries"\s*:\s*\[(.*?)\]', text, re.S)
        data['queries'] = re.findall(r'"((?:[^"\\]|\\.)*)"', mq.group(1)) if mq else []
    status, qs = 'success', []
    if isinstance(data, dict) and isinstance(data.get('queries'), list):
        qs = [str(x).strip() for x in data['queries'] if str(x).strip()][:MAX_QUERIES]
    if not qs:                                                        # P0 array rules as the fallback
        a, b = text.find('['), text.rfind(']')
        try:
            arr = json.loads(text[a:b + 1]) if a != -1 and b > a else None
            qs = [str(x).strip() for x in arr if str(x).strip()][:MAX_QUERIES] if isinstance(arr, list) else []
        except ValueError:
            qs = []
        status = 'decomposition_fallback_array' if qs else 'fallback'
    if not qs:
        qs = [question]
    roles = {}
    for name, _, _ in ROLES:
        v = data.get(name) if isinstance(data, dict) else None
        v = v.strip() if isinstance(v, str) else ''
        roles[name] = v or question
    return {'planner_status': status, 'fallback_used': status == 'fallback', 'queries': qs, 'role_queries': roles}


def merge_queries(decomposition: list, role_queries: dict) -> tuple[list, dict]:
    """Final planner query list (decomposition / P1-repaired queries first, then roles) and the role of each role query in that list."""
    final = list(dict.fromkeys(q for q in decomposition if q))
    role_of = {}
    for name, _, _ in ROLES:
        q = role_queries.get(name)
        if q and q not in final:
            final.append(q); role_of[q] = name
    return final, role_of
