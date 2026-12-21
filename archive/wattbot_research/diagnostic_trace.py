"""Opt-in native stage receipts; observations never participate in selection."""
from copy import copy
from dataclasses import asdict
import hashlib

from wattbot.generation.planning import analyze
from wattbot.storage import save


def node_receipt(node):
    metadata = node.metadata or {}
    return {'node_id': node.node_id, 'doc_id': metadata.get('document_id'),
        'page': metadata.get('page'), 'parent_id': getattr(node, 'parent_id', None),
        'source_sha256': metadata.get('source_sha256'),
        'text_sha256': hashlib.sha256(node.text.encode('utf-8')).hexdigest()}


def match_receipts(matches):
    return [dict(node_receipt(match.node), score=float(match.score)) for match in matches]


class ObservedStore:
    def __init__(self, original, trace):
        self.original, self.trace = original, trace

    def __getattr__(self, name):
        return getattr(self.original, name)

    async def search(self, *args, **kwargs):
        result = await self.original.search(*args, **kwargs)
        self.trace.record('initial_dense_candidates', candidates=match_receipts(result),
            top_k=kwargs.get('k'), query_index=self.trace.dense_calls)
        self.trace.dense_calls += 1
        return result

    async def search_bm25(self, *args, **kwargs):
        result = await self.original.search_bm25(*args, **kwargs)
        self.trace.record('initial_sparse_candidates', query=args[0] if args else kwargs.get('query'),
                          candidates=match_receipts(result))
        return result

    async def get_node(self, identifier):
        result = await self.original.get_node(identifier)
        self.trace.record('hierarchy_node', **node_receipt(result))
        return result

    async def get_context(self, identifier, **kwargs):
        result = await self.original.get_context(identifier, **kwargs)
        self.trace.record('parent_expansion', requested_node=identifier,
            expansion_depth=kwargs, nodes=[node_receipt(node) for node in result])
        return result


class PipelineDiagnostics:
    def __init__(self, directory=None, maximum_events=20000):
        if type(maximum_events) is not int or not 1 <= maximum_events <= 20000:
            raise ValueError('Diagnostic event bound must be explicit')
        self.directory, self.maximum_events = directory, maximum_events
        self.events, self.dropped_events, self.dense_calls = [], 0, 0
        self.question_id = None

    def begin(self, question):
        self.events, self.dropped_events, self.dense_calls = [], 0, 0
        self.question_id = question.id
        self.record('question_requirements', requirements=asdict(analyze(question)),
                    semantic_matching_is_not_verified=True)

    def record(self, stage, **values):
        if len(self.events) >= self.maximum_events:
            self.dropped_events += 1
            return
        self.events.append({'stage': stage, **values})

    def attach(self, pipeline):
        if getattr(pipeline, '_diagnostics', None) is self:
            return pipeline
        observed = copy(pipeline)
        observed._diagnostics = self
        observed._store = ObservedStore(observed.store, self)
        for name, stage in [('_deduplicate_matches','deduplication'),('_rerank_matches','native_reranking')]:
            original = getattr(observed, name)
            def instrument(matches, original=original, stage=stage):
                before = match_receipts(matches)
                result = original(matches)
                retained = {match.node.node_id for match in result}
                seen, rejected = set(), []
                for item in before:
                    if item['node_id'] not in retained or item['node_id'] in seen:
                        reason = ('duplicate_node_id' if stage=='deduplication' else 'aggregated_duplicate_node') if item['node_id'] in seen else 'not_retained_by_native_stage'
                        rejected.append(dict(item, reason=reason))
                    seen.add(item['node_id'])
                self.record(stage, before=before, after=match_receipts(result),
                    rejected=rejected,
                    duplicate_occurrences_removed=len(before)-len(result))
                return result
            setattr(observed, name, instrument)
        return observed

    def packed_prompt(self, question, packets, prompt):
        plan = analyze(question)
        self.record('scientific_packed_context', prompt_sha256=hashlib.sha256(prompt.encode()).hexdigest(),
            prompt_utf8_bytes=len(prompt.encode()), packets=[{'id': packet.id,'doc_id':packet.doc_id,
                'page':packet.page,'source_sha256':packet.source_sha256,
                'text_sha256':hashlib.sha256(packet.text.encode()).hexdigest(),
                'question_entity_mentions':[entity for entity in plan.entities if entity.casefold() in packet.text.casefold()],
                'question_scope_mentions':[scope for scope in plan.scope if scope.casefold() in packet.text.casefold()],
                'match_status':'lexical_observation_not_entailment'} for packet in packets])

    def commit(self):
        if self.directory is not None:
            self.directory.mkdir(parents=True, exist_ok=True)
            save(self.directory / f'{self.question_id}.json', self.receipt())

    def receipt(self):
        return {'question_id':self.question_id,'events':self.events,'dropped_events':self.dropped_events,
            'complete':self.dropped_events==0,'diagnostic_only':True,'selection_behavior_changed':False}
