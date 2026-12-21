"""Source-local scope reservations for candidate navigation, never entailment."""
import re

from wattbot.corpus.store import table_rows
from wattbot.generation.planning import analyze
from wattbot.retrieval.source_selection import RATE_RANGE, rate_requirements


METRICS = {
    'energy': ('energy', 'electricity', 'kwh', 'mwh', 'joule'),
    'emissions': ('emission', 'emissions', 'carbon', 'co2', 'tco2e'),
    'parameters': ('parameter', 'parameters', 'params'),
    'water': ('water', 'liter', 'liters', 'litre', 'gallon'),
    'cost': ('cost', 'costs', 'usd', 'dollar'),
}
SCENARIOS = {
    'training': ('training', 'pretraining', 'fine-tuning', 'finetuning'),
    'inference': ('inference', 'serving'),
    'operational': ('operational', 'operation'),
    'embodied': ('embodied', 'manufacturing'),
    'site water': ('site water',), 'source water': ('source water',),
    'measured': ('measured',), 'projected': ('projected', 'projection'),
}
GENERIC_ENTITIES = {'in', 'how', 'what', 'which', 'true', 'false', 'the', 'a', 'an',
                    'model', 'models', 'energy', 'compare', 'ratio', 'gpu', 'types', 'llm'}


def terms(text):
    return set(re.findall(r'[a-z0-9]+', text.casefold()))


def contains(text, phrase):
    return bool(re.search(r'(?<!\w)' + re.escape(phrase.casefold()) + r'(?!\w)', text.casefold()))


def requirements(question):
    plan = analyze(question)
    entities = [' '.join(word for word in entity.split() if word.casefold() not in GENERIC_ENTITIES)
                for entity in plan.entities]
    entities = list(dict.fromkeys(entity for entity in entities if entity))
    if len(entities) > 1:
        entities = [entity for entity in entities if not re.search(re.escape(entity) + r"['’]s\b", question.question)]
    clauses = re.split(r'\b(?:than|versus|whereas|while|compared to)\b|;', question.question, flags=re.I)
    metric_names = [name for name, aliases in METRICS.items() if any(contains(question.question, alias) for alias in aliases)]
    if not metric_names:
        metric_names = [name for name, aliases in METRICS.items() if any(contains(question.answer_unit, alias) for alias in aliases)]
    roles = []
    for clause in clauses:
        local_entities = [entity for entity in entities if contains(clause, entity)] or [None]
        years = sorted(set(re.findall(r'\b(?:19|20)\d{2}\b', clause)))
        scenarios = [name for name, aliases in SCENARIOS.items() if any(contains(clause, alias) for alias in aliases)] or [None]
        for entity in local_entities:
            for scenario in scenarios:
                role = {'entity': entity, 'years': years, 'scenario': scenario, 'metrics': metric_names,
                        'numeric': bool(metric_names) and question.answer_unit.casefold() != 'is_blank'}
                if role not in roles:
                    roles.append(role)
    rates = rate_requirements(question)
    if rates:
        roles.append({'entity': None, 'years': [], 'scenario': None, 'metrics': [],
                      'numeric': False, 'rates': [(item['lower'], item['upper']) for item in rates]})
    return roles if entities or metric_names or rates else []


def aliases_for(entity, text):
    if entity is None:
        return []
    aliases = [entity]
    for long_name, short_name in re.findall(r'([A-Za-z][A-Za-z -]{2,70})\s*\(([A-Z][A-Z0-9-]{1,12})\)', text):
        if contains(long_name, entity) or entity.casefold() == short_name.casefold():
            aliases.extend([long_name.strip(), short_name])
    return list(dict.fromkeys(aliases))


def local_views(text):
    table = table_rows(text)
    if table:
        header = ' '.join(table['header']['cells'])
        footnotes = ' '.join(line for line in text.splitlines() if re.match(r'^\s*(?:Note|[a-z][.):])', line))
        return [' '.join([header, ' '.join(row['cells']), footnotes]) for row in table['rows']]
    return [text[start:start + 500] for start in range(0, max(1, len(text)), 350)]


class ScopeSelector:
    def __init__(self, question, candidate_nodes, packets):
        self.roles = requirements(question)
        self.alias_text = question.question + '\n' + '\n'.join(node.text for node in candidate_nodes.values())
        self.aliases = {index: aliases_for(role['entity'], self.alias_text) for index, role in enumerate(self.roles)}
        self.covered = set()
        self.profiles = {identifier: self.profile(node.text) for identifier, node in candidate_nodes.items()}
        for packet in packets:
            self.covered |= {index for index in self.profile(packet.text)['roles']
                             if self.roles[index]['entity'] or self.roles[index].get('rates')}
        self.initial_covered = sorted(self.covered)
        self.decisions = []
        self.selected_variants = {}

    def profile(self, text):
        matched, conflicts = set(), []
        views = local_views(text)
        for index, role in enumerate(self.roles):
            aliases = self.aliases[index]
            for view in views:
                if aliases and not any(contains(view, alias) for alias in aliases):
                    continue
                if role['metrics'] and not any(any(contains(view, alias) for alias in METRICS[metric]) for metric in role['metrics']):
                    continue
                source_years = set(re.findall(r'\b(?:19|20)\d{2}\b', view))
                if role['years'] and source_years and not set(role['years']) & source_years:
                    conflicts.append(f'year:{index}')
                    continue
                if role['scenario'] and not any(contains(view, alias) for alias in SCENARIOS[role['scenario']]):
                    continue
                quantity_view = re.sub(r'\b(?:19|20)\d{2}\b', '', view)
                if role['numeric'] and not re.search(r'(?<!\w)\d+(?:[.,]\d+)?(?!\w)', quantity_view):
                    continue
                if role.get('rates'):
                    from decimal import Decimal
                    source_rates = {(Decimal(match[1]), Decimal(match[2])) for match in RATE_RANGE.finditer(view)}
                    if not {(Decimal(lower), Decimal(upper)) for lower, upper in role['rates']} <= source_rates:
                        conflicts.append(f'rate:{index}')
                        continue
                matched.add(index)
        quantities = tuple(sorted(set(re.findall(r'(?<!\w)\d+(?:[.,]\d+)?(?!\w)',
            re.sub(r'\b(?:19|20)\d{2}\b', '', text)))))
        return {'roles': matched, 'conflicts': sorted(set(conflicts)), 'quantities': quantities,
                'contradiction_cue': bool(re.search(r'\b(?:contradict|disagree|not|exclude|uncertain)\w*\b', text, re.I))}

    def alternative(self, profile):
        signature = (profile['quantities'], profile['contradiction_cue'])
        return any(self.roles[index]['entity'] and index in self.selected_variants and
                   signature not in self.selected_variants[index] for index in profile['roles'])

    def next_candidate(self, candidates):
        if not self.roles:
            return candidates[0]
        ranked = sorted(candidates, key=lambda item: (
            -len(self.profiles[item[2]]['roles'] - self.covered),
            -int(self.alternative(self.profiles[item[2]])),
            len(self.profiles[item[2]]['conflicts']),
            tuple(-value for value in item[0]), item[1], item[2]))
        chosen = ranked[0]
        if not self.profiles[chosen[2]]['roles'] - self.covered and not self.alternative(self.profiles[chosen[2]]):
            return None
        return chosen

    def retain(self, packet):
        profile = self.profile(packet.text)
        gain = profile['roles'] - self.covered
        possible_alternative = self.alternative(profile)
        if self.roles and not gain and not possible_alternative:
            return False
        self.covered |= profile['roles']
        signature = (profile['quantities'], profile['contradiction_cue'])
        for index in profile['roles']:
            self.selected_variants.setdefault(index, set()).add(signature)
        self.decisions.append({'id': packet.id, 'new_roles': sorted(gain),
            'conflicts': profile['conflicts'], 'contradiction_cue': profile['contradiction_cue'],
            'possible_conflicting_quantity_or_polarity': possible_alternative})
        return True

    def trace(self):
        return {'mechanism': 'Source-local role reservations; heuristic compatibility, not verified entailment',
            'requirements': self.roles, 'initial_covered_roles': self.initial_covered,
            'covered_roles': sorted(self.covered),
            'unresolved_roles': sorted(set(range(len(self.roles))) - self.covered),
            'profiles': {identifier: dict(profile, roles=sorted(profile['roles'])) for identifier, profile in self.profiles.items()},
            'selected': self.decisions}
