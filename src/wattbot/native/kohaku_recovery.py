"""Targeted queries through the same native Kohaku store/ranking/expansion.

The proof head supplies already planned recovery queries. No additional LLM
planner or generic hybrid retriever runs, and no index is rebuilt or modified.
"""
from copy import copy
import asyncio
import hashlib
import re
from collections import deque
from decimal import Decimal
from pathlib import Path
import shutil
import tempfile
import time

from wattbot.contracts import ContractError
from wattbot.grounding.scientific import native_packets, proof_prompt


# All already-retrieved documents share the SAME global node budget. An
# insertion-order document cutoff can silently exclude a retrieved source.
PAGE_RECOVERY_LIMITS = {'documents': 2048, 'nodes': 2048, 'packets': 6, 'new_prompt_bytes': 32768}
OPERAND_FOLLOWUP_TIMEOUT_SECONDS = 120
PAGE_STOP_WORDS = frozenset('a an the of in on at to for from with by and or is are was were '
    'be been being which what how who when where according paper study report reports '
    'reported many much missing evidence source operand required please'.split())


def _close_temporary_kohaku_store(store):
    """Release every SQLite-backed handle before deleting a Windows temp copy."""
    if store is None:
        return
    for name in ("_kv", "_vectors", "_para_full_vectors", "_image_vectors", "_bm25"):
        handle = getattr(store, name, None)
        close = getattr(handle, "close", None)
        if callable(close):
            close()
        setattr(store, name, None)
    executor = getattr(store, "_executor", None)
    shutdown = getattr(executor, "shutdown", None)
    if callable(shutdown):
        shutdown(wait=True)


def recover_geometry_tables(question, corpus, packets, table_cache, *,
                            prompt_builder=proof_prompt, request_check=None, preferred_pages=()):
    """Opt-in original-page fallback over already retrieved evidence, bounded as A."""
    from wattbot.contracts import EvidenceError
    from wattbot.grounding.operand_verification import identifier_present
    from wattbot.retrieval.scope_selection import requirements, METRICS
    roles = requirements(question)
    entities = [role['entity'] for role in roles if role['entity']]
    metric_aliases = {alias for role in roles for metric in role['metrics'] for alias in METRICS[metric]}
    pages = {}
    for packet in packets:
        if packet.page and packet.source_kind != 'original_pdf_geometry_table':
            key = (packet.doc_id, packet.page)
            count = sum(identifier_present(e, packet.text) for e in entities)
            # Navigation priority only: a retrieved table caption makes a page
            # eligible for geometry checking, never establishes a cell binding.
            captions = re.findall(r'\bTable\s+\d+[.:]\s*[^\n]*(?:\n[^\n]*)?', packet.text, re.I)
            caption = ' '.join(captions)
            caption_metric = any(re.search(r'(?<!\w)' + re.escape(alias) + r'(?!\w)', caption, re.I) for alias in metric_aliases)
            score = (int(count > 0 and caption_metric), int(count > 0 and bool(captions)), count)
            pages[key] = max(pages.get(key, (0, 0, 0)), score)
    # Prefer entity-linked table captions for the requested metric. Actual
    # search results break relevance ties; their mere origin must not let
    # unrelated pages starve a recovered, more relevant original table.
    preferred_pages = set(preferred_pages)
    candidates = sorted(pages, key=lambda key: (
        tuple(-v for v in pages[key]), key not in preferred_pages, key))[:2]
    base = len(prompt_builder(question, packets).encode('utf-8'))
    extra, rejected = [], []
    seen = {p.id for p in packets}
    for doc_id, page in candidates:
        key = (doc_id, page, corpus.documents[doc_id]['source_sha256'], 'geometry')
        try:
            if key not in table_cache:
                table_cache[key] = corpus.recover_tables(doc_id, page, geometry_adapter=True)
            for packet in table_cache[key]:
                if packet.id in seen or len(extra) >= PAGE_RECOVERY_LIMITS['packets']:
                    continue
                prompt = prompt_builder(question, packets + extra + [packet])
                if len(prompt.encode('utf-8')) - base > PAGE_RECOVERY_LIMITS['new_prompt_bytes']:
                    rejected.append({'id': packet.id, 'reason': 'new_prompt_byte_cap'})
                    continue
                if request_check is not None:
                    request_check(prompt)
                extra.append(packet)
                seen.add(packet.id)
        except (EvidenceError, ContractError) as exc:
            rejected.append({'doc_id': doc_id, 'page': page, 'reason': str(exc)})
    return extra, {'selected_ids': [p.id for p in extra], 'rejected_packets': rejected,
                   'eligible_pages': [{'doc_id': doc, 'page': page, 'score': list(pages[(doc, page)])}
                                      for doc, page in candidates],
                   'new_prompt_bytes': len(prompt_builder(question, packets + extra).encode('utf-8')) - base,
                   'limits': dict(PAGE_RECOVERY_LIMITS), 'paid_calls': 0, 'index_rebuilt': False}


def page_terms(text):
    # Navigation must recognize the same reviewed metric/scenario inflections
    # already accepted by requirement planning. This never establishes entailment.
    aliases = {'parameters': 'parameter', 'pretraining': 'training'}
    return {aliases.get(term, term) for term in re.findall(r'[a-z0-9]+', text.casefold())} - PAGE_STOP_WORDS


def question_anchor_pages(question, corpus):
    """Bounded source navigation for literal model/version IDs missed by dense retrieval.

    Corpus text selects native pages to inspect, never supplies a proof packet.
    Pure years/numbers, gold references and model-generated document IDs cannot
    trigger this discovery path. Native node/PDF identity is checked afterward.
    """
    from wattbot.grounding.operand_verification import identifier_present
    terms = page_terms(question.question)
    anchors = {t for t in terms if any(c.isalpha() for c in t) and any(c.isdigit() for c in t)}
    anchors -= {'co2', 'co2e', 'ch4', 'n2o'}  # Metric/formula tokens are not model/version discovery anchors.
    if not anchors:
        return []
    candidates = {}
    for chunk in getattr(corpus, 'chunks', []):
        doc, page, text = chunk.get('doc_id'), chunk.get('page_number'), chunk.get('text', '')
        if doc not in corpus.documents or type(page) is not int or page < 1 or not isinstance(text, str):
            continue
        matched = {anchor for anchor in anchors if identifier_present(anchor, text)}
        if not matched:
            continue
        score = (len(matched), len(terms & page_terms(text)), int(chunk.get('content_type') == 'table'))
        key = (doc, page)
        candidates[key] = max(candidates.get(key, (0, 0, 0)), score)
    return [{'doc_id': doc, 'page': page, 'score': list(score)} for (doc, page), score in
            sorted(candidates.items(), key=lambda item: (tuple(-v for v in item[1]), item[0]))[:4]]


def pack_recovery(question, packets, candidates, *, prompt_builder=proof_prompt, request_check=None):
    """One shared addition budget, after structural recovery, for every query origin.

    A source-verified table contains bindings absent from its flat rendition.
    Consider it before ordinary additions; never remove existing prompt sources.
    Other candidates retain their upstream retrieval order.
    """
    ordered = sorted(candidates, key=lambda p: (
        p.source_kind != 'original_pdf_geometry_table',
        bool(re.fullmatch(r'\s*Page\s+\d+\s*', p.text))))
    baseline = len(prompt_builder(question, packets).encode('utf-8'))
    selected, rejected = [], []
    seen = {p.id for p in packets}
    fingerprints = {(p.doc_id, p.page, p.text) for p in packets}
    for packet in ordered:
        fingerprint = (packet.doc_id, packet.page, packet.text)
        if packet.id in seen or fingerprint in fingerprints:
            continue
        reason = None
        prompt = prompt_builder(question, packets + selected + [packet])
        if len(selected) >= PAGE_RECOVERY_LIMITS['packets']:
            reason = 'packet_cap'
        elif len(prompt.encode('utf-8')) - baseline > PAGE_RECOVERY_LIMITS['new_prompt_bytes']:
            reason = 'new_prompt_byte_cap'
        elif request_check is not None:
            try:
                request_check(prompt)
            except ContractError as exc:
                rejected.append({'id': packet.id, 'reason': 'request_contract', 'issue': str(exc)})
                continue
        if reason:
            rejected.append({'id': packet.id, 'reason': reason})
            continue
        selected.append(packet)
        seen.add(packet.id)
        fingerprints.add(fingerprint)
    return selected, {'selected_ids': [p.id for p in selected], 'rejected_packets': rejected,
        'total_recovery_packets': len(selected), 'limits': dict(PAGE_RECOVERY_LIMITS),
        'total_new_prompt_bytes': len(prompt_builder(question, packets + selected).encode('utf-8')) - baseline}


def operand_recovery_queries(question):
    from wattbot.generation.planning import analyze
    from wattbot.retrieval.scope_selection import requirements
    plan = analyze(question)
    if plan.answer_type not in {'scalar', 'pair', 'range'}:
        return []
    roles = [role for role in requirements(question) if role['entity'] and role['metrics']]
    entities = list(dict.fromkeys(role['entity'] for role in roles))
    if not entities or len(entities) > 2:
        return []
    scenarios = list(dict.fromkeys(role['scenario'] for role in roles if role['scenario']))
    if len(entities) == 1 and len(scenarios) != 2:
        return []
    selected_roles = ([next(role for role in roles if role['entity'] == entity) for entity in entities]
                      if len(entities) == 2 else
                      [next(role for role in roles if role['scenario'] == scenario) for scenario in scenarios])
    queries = []
    for role in selected_roles:
        entity = role['entity']
        owner = re.search(r"\b([A-Za-z][\w-]*)['’]s\s+" + re.escape(entity) + r'\b', question.question)
        anchor = (owner.group(1) + ' ' if owner else '') + entity
        qualifiers = list(role['years'])
        if queries or len(entities) == 1:
            scenario = role['scenario'] or (scenarios[0] if len(scenarios) == 1 else None)
            qualifiers += ([scenario] if scenario else []) + role['metrics']
        query = ' '.join([anchor] + qualifiers)
        if len(query) <= 500 and query not in queries:
            queries.append(query)
        if len(queries) == 2:
            break
    return queries if len(queries) == 2 else []


async def recover_question_pages(pipeline, question, corpus, raw, packets, *,
                                 prompt_builder=proof_prompt, request_check=None, scope_operand_selection=False,
                                 candidate_evidence=None):
    missing = raw.get('missing', [])
    if not isinstance(missing, list) or any(not isinstance(item, str) for item in missing):
        raise ContractError('Missing evidence descriptions must be strings')
    question_terms = page_terms(question.question)
    missing_terms = page_terms(' '.join(missing)[:4000])
    anchors = {term for term in question_terms if any(char.isdigit() for char in term)}
    documents = list(dict.fromkeys(packet.doc_id for packet in packets))[:PAGE_RECOVERY_LIMITS['documents']]
    discovery = question_anchor_pages(question, corpus) if candidate_evidence is None else []
    discovery_pages = {}
    for item in discovery:
        discovery_pages.setdefault(item['doc_id'], set()).add(item['page'])
    documents = list(dict.fromkeys([*discovery_pages, *documents]))[:PAGE_RECOVERY_LIMITS['documents']]
    pending = deque((doc_id, doc_id) for doc_id in documents)
    visited, candidates, examined = set(), [], {doc_id: 0 for doc_id in documents}
    verified_documents = set()
    candidate_nodes = {}
    trace = {'limits': dict(PAGE_RECOVERY_LIMITS), 'eligible_documents': documents,
        'question_terms': sorted(question_terms), 'missing_terms': sorted(missing_terms),
        'candidate_scores': [], 'selected_ids': [], 'rejected_packets': [],
        'paid_recovery_calls': 0, 'index_rebuilt': False,
        'mechanism': 'Question-directed original native hierarchy complement; lexical relevance is not entailment'}
    trace['question_anchor_page_discovery'] = discovery
    if candidate_evidence is not None:
        pending.clear()
        identifiers = list(dict.fromkeys(item['node_id'] for item in candidate_evidence))
        receipts = {item['node_id']: item for item in candidate_evidence}
        trace['native_candidate_nodes'] = len(identifiers)
        trace['native_candidate_pool_truncated'] = len(identifiers) > PAGE_RECOVERY_LIMITS['nodes']
        for identifier in identifiers[:PAGE_RECOVERY_LIMITS['nodes']]:
            node = await pipeline.store.get_node(identifier)
            receipt = receipts[identifier]
            if node.node_id != identifier:
                raise ContractError('Native recovery candidate identity changed')
            if (node.metadata.get('document_id') != receipt['doc_id'] or
                    node.metadata.get('page') != receipt['page'] or node.text != receipt['text']):
                raise ContractError('Native recovery candidate provenance changed')
            if node.kind.value != 'paragraph':
                continue
            doc_id = node.metadata.get('document_id')
            if doc_id not in corpus.documents or node.metadata.get('source_sha256') != corpus.documents[doc_id]['source_sha256']:
                raise ContractError('Native recovery candidate PDF identity changed or absent')
            verified_documents.add(doc_id)
            terms = page_terms(node.text)
            if question_terms & terms:
                score = (len(anchors & terms), len(question_terms & terms), len(missing_terms & terms))
                candidates.append((score, doc_id, node.node_id))
                candidate_nodes[node.node_id] = node
        trace['native_candidate_documents'] = sorted(verified_documents)
        trace['native_candidate_reads'] = min(len(identifiers), PAGE_RECOVERY_LIMITS['nodes'])
        trace['mechanism'] = 'Existing bounded page packer over newly retrieved native parents; no new selector'
    while pending and len(visited) < PAGE_RECOVERY_LIMITS['nodes']:
        doc_id, identifier = pending.popleft()
        if identifier in visited:
            continue
        visited.add(identifier)
        node = await pipeline.store.get_node(identifier)
        if node.node_id != identifier or node.metadata.get('document_id') != doc_id:
            raise ContractError('Question page recovery crossed native node/document identity')
        source_hash = node.metadata.get('source_sha256')
        inherited_section_hash = (node.kind.value == 'section' and source_hash is None and doc_id in verified_documents)
        if not inherited_section_hash and source_hash != corpus.documents[doc_id]['source_sha256']:
            raise ContractError('Question page recovery PDF identity changed or absent')
        if identifier == doc_id:
            verified_documents.add(doc_id)
        examined[doc_id] += 1
        if node.kind.value in {'document', 'section'}:
            children = [(doc_id, child) for child in sorted(set(node.child_ids))]
            if doc_id in discovery_pages:
                # Visit the already indexed target page before unrelated leaves.
                # Read section identity first; never infer page from a node ID.
                if node.kind.value == 'section' and node.metadata.get('page') not in discovery_pages[doc_id]:
                    continue
                pending.extendleft(reversed(children))
            else:
                pending.extend(children)
        elif node.kind.value == 'paragraph':
            terms = page_terms(node.text)
            overlap = question_terms & terms
            if overlap:
                score = (len(anchors & terms), len(overlap), len(missing_terms & terms))
                candidates.append((score, doc_id, node.node_id))
                if scope_operand_selection:
                    candidate_nodes[node.node_id] = node
    candidates.sort(key=lambda candidate: (tuple(-value for value in candidate[0]), candidate[1], candidate[2]))
    trace['examined_nodes_by_document'] = examined
    trace['visited_nodes'] = len(visited)
    trace['traversal_incomplete'] = bool(pending)
    trace['candidate_scores'] = [{'node_id': identifier, 'doc_id': doc_id, 'score': list(score)}
                                  for score, doc_id, identifier in candidates]
    baseline_bytes = len(prompt_builder(question, packets).encode('utf-8'))
    selected = []
    seen_ids = {packet.id for packet in packets}
    seen_text = {(packet.doc_id, packet.page, packet.text) for packet in packets}
    selector = None
    if scope_operand_selection:
        from wattbot.retrieval.scope_selection import ScopeSelector
        selector = ScopeSelector(question, candidate_nodes, packets)
    remaining = list(candidates)
    while remaining:
        if len(selected) == PAGE_RECOVERY_LIMITS['packets']:
            break
        chosen = selector.next_candidate(remaining) if selector else remaining[0]
        if chosen is None:
            break
        remaining.remove(chosen)
        score, doc_id, identifier = chosen
        context = await pipeline.store.get_context(identifier, parent_depth=1, child_depth=0)
        for node in context:
            if node.metadata.get('document_id') != doc_id:
                raise ContractError('Question page context crossed document identity')
            source_hash = node.metadata.get('source_sha256')
            inherited_section_hash = (node.kind.value == 'section' and source_hash is None and doc_id in verified_documents)
            if not inherited_section_hash and source_hash != corpus.documents[doc_id]['source_sha256']:
                raise ContractError('Question page context PDF identity changed or absent')
            if node.kind.value not in {'paragraph', 'section'}:
                continue
            page = node.metadata.get('page')
            if type(page) is not int or page < 1:
                raise ContractError('Question page context has no original PDF page')
            if node.kind.value == 'section' and re.fullmatch(r'\s*Page\s+\d+\s*', node.text):
                trace.setdefault('navigation_only_sections_skipped', []).append(node.node_id)
                continue
            evidence = {'doc_id': doc_id, 'node_id': node.node_id, 'text': node.text,
                        'page': page, 'metadata': node.metadata}
            packet = native_packets({'evidence': [evidence]}, corpus)[0]
            fingerprint = (packet.doc_id, packet.page, packet.text)
            if packet.id in seen_ids or fingerprint in seen_text:
                continue
            if len(selected) == PAGE_RECOVERY_LIMITS['packets']:
                break
            prompt = prompt_builder(question, packets + selected + [packet])
            if len(prompt.encode('utf-8')) - baseline_bytes > PAGE_RECOVERY_LIMITS['new_prompt_bytes']:
                trace['rejected_packets'].append({'id': packet.id, 'reason': 'new_prompt_byte_cap'})
                continue
            if request_check is not None:
                try:
                    request_check(prompt)
                except ContractError as exc:
                    trace['rejected_packets'].append({'id': packet.id, 'reason': 'request_contract', 'issue': str(exc)})
                    continue
            if selector and not selector.retain(packet):
                continue
            selected.append(packet)
            seen_ids.add(packet.id)
            seen_text.add(fingerprint)
    trace['selected_ids'] = [packet.id for packet in selected]
    trace['new_prompt_bytes'] = len(prompt_builder(question, packets + selected).encode('utf-8')) - baseline_bytes
    trace['packet_cap_reached'] = len(selected) == PAGE_RECOVERY_LIMITS['packets']
    if selector:
        trace['scope_operand_selection'] = selector.trace()
    return selected, trace


class TargetedQueryPlanner:
    def __init__(self, queries):
        self.queries = queries

    async def plan(self, question):
        return self.queries


async def recover_native(pipeline, question, corpus, queries):
    if (not isinstance(queries, list) or not 1 <= len(queries) <= 2 or
            any(not isinstance(query, str) or not query.strip() or len(query) > 500 for query in queries)):
        raise ContractError('One or two bounded native recovery queries required')
    recovery = copy(pipeline)
    recovery._planner = TargetedQueryPlanner(list(dict.fromkeys(queries)))
    diagnostics = getattr(recovery, '_diagnostics', None)
    if diagnostics is not None:
        diagnostics.record('recovery_queries', queries=queries, query_origin='proof_planned_or_existing_rate_guard')
        diagnostics.dense_calls = 0
    start = time.perf_counter()
    result = await recovery.retrieve(question.question)
    evidence = [{'doc_id': snippet.metadata['document_id'], 'node_id': snippet.node_id,
                 'text': snippet.text, 'page': snippet.metadata.get('page'), 'metadata': snippet.metadata}
                for snippet in result.snippets]
    packets = native_packets({'evidence': evidence}, corpus)
    if diagnostics is not None:
        diagnostics.record('native_selected_context', evidence=evidence,
            native_matches=[{'node_id':match.node.node_id,'doc_id':match.node.metadata.get('document_id'),
                'page':match.node.metadata.get('page'),'score':float(match.score)} for match in getattr(result,'matches',[])])
    return packets, {'queries': queries, 'evidence_ids': [packet.id for packet in packets],
        'elapsed_seconds': time.perf_counter() - start, 'paid_recovery_calls': 0,
        'mechanism': 'Pinned RAGPipeline.retrieve; same Jina/store/dedup/frequency/parent expansion; proof-planned queries',
        'evidence': evidence, 'index_rebuilt': False}


async def recover_gap_queries(pipeline, question, corpus, queries, *, index_db, reference):
    """Run exact targeted queries through the pinned pipeline on a verified DB copy.

    ``RAGPipeline.retrieve`` is used directly. Its model-backed planner is
    replaced by the already validated Step 3 query list; ``run_qa`` and chat
    completion are never called. A temporary copy prevents KohakuVault's
    initialization/packing behavior from touching the pinned SQLite index.
    """
    from wattbot.evidence.chains import EvidenceExtractionError, KohakuEvidence, ProcessingOutcome, SourceAnchorInvalidError, SourceHierarchy, canonical_kohaku_evidence
    from wattbot.evidence.gap_recovery import RecoveryBatch, RecoveryExecutionStatus
    from wattbot.common import file_hash
    from wattbot.native.backbone_protocol import KOHAKU_COMMIT, reference_pin
    from dataclasses import replace

    if (not isinstance(queries, (tuple, list)) or not 1 <= len(queries) <= 2 or
            any(not isinstance(query.query_text, str) or not query.query_text.strip() or
                len(query.query_text) > 500 for query in queries)):
        raise ContractError('One or two bounded typed Step 3 recovery queries are required')
    index_db = Path(index_db).resolve()
    if index_db.name != 'native.db' or not index_db.is_file():
        return RecoveryBatch(processing_outcome=ProcessingOutcome.EXTRACTION_FAILED,
            execution_status=RecoveryExecutionStatus.SOURCE_DOCUMENT_UNAVAILABLE,
            error_class='FileNotFoundError', error_reason='Pinned Kohaku native.db is unavailable.')
    wal = Path(str(index_db) + '-wal')
    if wal.exists() and wal.stat().st_size:
        return RecoveryBatch(processing_outcome=ProcessingOutcome.SOURCE_ANCHOR_INVALID,
            execution_status=RecoveryExecutionStatus.SOURCE_ANCHOR_INVALID,
            error_class='NonEmptyWAL', error_reason='Pinned index has uncheckpointed WAL data; snapshot copy is refused.')
    before_hash = file_hash(index_db)
    query_texts = list(dict.fromkeys(query.query_text for query in queries))
    if len(query_texts) != len(queries):
        return RecoveryBatch(processing_outcome=ProcessingOutcome.INVALID_REQUIREMENTS,
            execution_status=RecoveryExecutionStatus.INVALID_REQUIREMENTS,
            error_class='DuplicateQuery', error_reason='Duplicate recovery queries reached the canonical adapter.')

    base_store = getattr(pipeline, 'store', None)
    while hasattr(base_store, 'original'):
        base_store = base_store.original
    embedder = getattr(pipeline, '_embedder', None)
    if base_store is None or embedder is None:
        return RecoveryBatch(processing_outcome=ProcessingOutcome.EXTRACTION_FAILED,
            execution_status=RecoveryExecutionStatus.RETRIEVAL_ADAPTER_UNAVAILABLE,
            error_class='MissingPipelineComponent', error_reason='Canonical Kohaku store/embedder is not attached.')
    if (getattr(pipeline, '_rerank_strategy', None) not in {None, 'frequency'} or
            getattr(pipeline, '_bm25_top_k', 0) != 0 or
            getattr(pipeline, '_parent_depth', 1) != 1 or
            getattr(pipeline, '_child_depth', 0) != 0 or
            getattr(pipeline, '_snippet_dedup', 'none') != 'none'):
        return RecoveryBatch(processing_outcome=ProcessingOutcome.INVALID_REQUIREMENTS,
            execution_status=RecoveryExecutionStatus.RETRIEVAL_CONFIG_INVALID,
            error_class='BackboneConfigMismatch', error_reason='Recovery pipeline settings differ from the pinned canonical retrieval contract.')

    counted = None

    class QueryPlanner:
        async def plan(self, _question):
            return list(query_texts)

    class CountedReadStore:
        def __init__(self, store):
            self.store = store
            self.search_count = 0
            self.bm25_count = 0
            self.context_count = 0
            self.hierarchy_node_count = 0
            self.query_nodes: dict[int, set[str]] = {}
            self.context_nodes: dict[str, set[int]] = {}

        def __getattr__(self, name):
            return getattr(self.store, name)

        async def search(self, *args, **kwargs):
            index = self.search_count
            self.search_count += 1
            result = await self.store.search(*args, **kwargs)
            self.query_nodes[index] = {match.node.node_id for match in result}
            return result

        async def search_bm25(self, *args, **kwargs):
            self.bm25_count += 1
            return await self.store.search_bm25(*args, **kwargs)

        async def get_context(self, node_id, **kwargs):
            self.context_count += 1
            result = await self.store.get_context(node_id, **kwargs)
            self.hierarchy_node_count += len(result)
            query_indexes = {index for index, node_ids in self.query_nodes.items() if node_id in node_ids}
            for node in result:
                self.context_nodes.setdefault(node.node_id, set()).update(query_indexes)
            return result

        async def get_node(self, *args, **kwargs):
            self.hierarchy_node_count += 1
            return await self.store.get_node(*args, **kwargs)

    try:
        from kohakurag.datastore import KVaultNodeStore
        from kohakurag.pipeline import RAGPipeline
        reference = Path(reference)
        reference_pin(reference, KOHAKU_COMMIT)
        with tempfile.TemporaryDirectory(prefix='wattbot-gap-retrieval-') as temporary:
            working_db = Path(temporary) / 'native.db'
            shutil.copyfile(index_db, working_db)
            if file_hash(working_db) != before_hash:
                raise ContractError('Read-only retrieval index copy hash mismatch.')
            store = KVaultNodeStore(working_db, dimensions=embedder.dimension)
            counted = CountedReadStore(store)
            retrieval = copy(pipeline)
            retrieval._store = counted
            retrieval._planner = QueryPlanner()
            retrieval._top_k = 6
            retrieval._top_k_final = None
            retrieval._bm25_top_k = 0
            result = await retrieval.retrieve(question.question, top_k=6, bm25_top_k=0)
            if counted.search_count != len(query_texts) or counted.bm25_count != 0:
                raise ContractError('Canonical retrieval fan-out differs from issued query count.')
            evidence_records = []
            for snippet in result.snippets:
                metadata = dict(snippet.metadata)
                evidence_records.append({"doc_id": metadata.get("document_id"),
                    "node_id": snippet.node_id, "text": snippet.text,
                    "page": metadata.get("page"), "metadata": metadata})
            returned_characters = sum(len(record["text"]) for record in evidence_records
                                      if isinstance(record.get("text"), str))
            if returned_characters > 48_000 or len(evidence_records) > 24:
                if file_hash(index_db) != before_hash:
                    raise SourceAnchorInvalidError('Pinned index SHA-256 changed during bounded recovery.')
                return RecoveryBatch(processing_outcome=ProcessingOutcome.CONTEXT_TRUNCATED,
                    execution_status=RecoveryExecutionStatus.CONTEXT_BUDGET_EXHAUSTED,
                    retrieval_operations=counted.search_count + counted.bm25_count,
                    hierarchy_node_lookups=counted.hierarchy_node_count,
                    error_class='RecoveryContextLimit',
                    error_reason=f'Canonical retrieval returned {len(evidence_records)} nodes and {returned_characters} characters; no evidence was truncated or assessed.')
            canonical = canonical_kohaku_evidence({"evidence": evidence_records}, corpus)
            query_to_nodes = {}
            index_by_query_id = {i: query.query_id for i, query in enumerate(queries)}
            for query_index, query_id in index_by_query_id.items():
                # Keep direct dense hits even when hierarchy expansion does
                # not call get_context for a returned snippet. Expanded nodes
                # remain attributed through the native seed/query mapping.
                direct = counted.query_nodes.get(query_index, set())
                expanded = {node_id for node_id, indexes in counted.context_nodes.items()
                            if query_index in indexes}
                query_to_nodes[query_id] = sorted(direct | expanded)
            if file_hash(index_db) != before_hash:
                raise SourceAnchorInvalidError('Pinned index SHA-256 changed during temporary-copy retrieval.')
            receipt = {"mechanism": "pinned RAGPipeline.retrieve on verified temporary native.db copy",
                "run_qa_called": False, "model_planner_called": False, "chat_completion_calls": 0,
                "local_embedding_call_count": 1, "targeted_queries": query_texts,
                "query_to_nodes": query_to_nodes, "dense_search_operations": counted.search_count,
                "bm25_search_operations": counted.bm25_count,
                "hierarchy_context_calls": counted.context_count,
                "hierarchy_nodes_read": counted.hierarchy_node_count,
                "top_k_per_query": 6, "parent_depth": 1, "child_depth": 0,
                "snippet_dedup": "none", "index_copy_sha256": file_hash(working_db),
                "pinned_index_sha256_before": before_hash,
                "pinned_index_sha256_after": file_hash(index_db),
                "returned_node_ids": [item.packet.chunk_id for item in canonical]}
            retrieval._store = None
            counted.store = None
            _close_temporary_kohaku_store(store)
            del retrieval
            import gc
            gc.collect()
            return RecoveryBatch(evidence=canonical, processing_outcome=ProcessingOutcome.SUCCESS,
                retrieval_operations=counted.search_count + counted.bm25_count,
                physical_requests=0, hierarchy_node_lookups=counted.hierarchy_node_count,
                receipt=receipt)
    except SourceAnchorInvalidError as exc:
        outcome = ProcessingOutcome.SOURCE_ANCHOR_INVALID
        execution_status = RecoveryExecutionStatus.SOURCE_ANCHOR_INVALID
        error_class = type(exc).__name__
        error_reason = str(exc)[:500]
    except (EvidenceExtractionError, ContractError) as exc:
        outcome = ProcessingOutcome.EXTRACTION_FAILED
        execution_status = RecoveryExecutionStatus.EVIDENCE_EXTRACTION_FAILED
        error_class = type(exc).__name__
        error_reason = str(exc)[:500]
    except TimeoutError as exc:
        outcome = ProcessingOutcome.ASSESSMENT_TIMEOUT
        execution_status = RecoveryExecutionStatus.RETRIEVAL_TIMEOUT
        error_class = type(exc).__name__
        error_reason = str(exc)[:500]
    except Exception as exc:
        outcome = ProcessingOutcome.EXTRACTION_FAILED
        execution_status = RecoveryExecutionStatus.RETRIEVAL_FAILED
        error_class = type(exc).__name__
        error_reason = str(exc)[:500]
    attempted_operations = (counted.search_count + counted.bm25_count) if counted is not None else 0
    if file_hash(index_db) != before_hash:
        outcome = ProcessingOutcome.SOURCE_ANCHOR_INVALID
        execution_status = RecoveryExecutionStatus.SOURCE_ANCHOR_INVALID
        error_class = 'PinnedIndexChanged'
        error_reason = 'Pinned source index hash changed during recovery; the original evidence remains authoritative.'
    return RecoveryBatch(processing_outcome=outcome, execution_status=execution_status,
        retrieval_operations=attempted_operations, physical_requests=0,
        hierarchy_node_lookups=counted.hierarchy_node_count if counted is not None else 0,
        error_class=error_class, error_reason=error_reason)


async def recover_incomplete(pipeline, question, corpus, raw, packets, issues, table_cache, *,
                             question_page_recovery=False, prompt_builder=proof_prompt, request_check=None,
                             scope_operand_selection=False, operand_query_fallback=False):
    queries = raw.get('recovery_queries', [])
    if any('request-rate range' in issue for issue in issues):
        from wattbot.retrieval.source_selection import rate_recovery_queries
        queries = rate_recovery_queries(question) or queries
    followup = False
    if not queries:
        derived = operand_recovery_queries(question) if operand_query_fallback and (issues or raw.get('status') == 'insufficient') else []
        followup = bool(derived)
        queries = derived or [question.question[:500]]
    try:
        work = recover_native(pipeline, question, corpus, queries)
        extra, trace = await asyncio.wait_for(work, OPERAND_FOLLOWUP_TIMEOUT_SECONDS) if followup else await work
    except (OSError, RuntimeError) as exc:
        if not followup:
            raise
        return [], {'operand_followup': {'query_origin': 'question_only', 'queries': queries,
                    'native_search_queries': len(queries), 'llm_planner_calls': 0,
                    'error_type': type(exc).__name__}, 'retention_gate': 'retrieval_failed_no_change'}
    if followup:
        try:
            extra, retention_trace = await asyncio.wait_for(recover_question_pages(pipeline, question, corpus, raw, packets,
                prompt_builder=prompt_builder, request_check=request_check, scope_operand_selection=scope_operand_selection,
                candidate_evidence=trace['evidence']), OPERAND_FOLLOWUP_TIMEOUT_SECONDS)
        except TimeoutError:
            trace['retention_gate'] = 'retention_timeout_no_change'
            return [], trace
        trace['operand_followup'] = {'query_origin': 'question_only', 'native_search_queries': len(queries),
            'llm_planner_calls': 0, 'scope_selector_dependency': scope_operand_selection,
            'retention': retention_trace}
        trace['retention_gate'] = 'source_coverage_not_verified' if extra else 'no_new_packet_retained'
        return extra, trace
    if any('request-rate range' in issue for issue in issues):
        selected, hierarchy_trace = await recover_source_hierarchy(pipeline, question, corpus, raw, packets)
        extra.extend(selected)
        trace['source_hierarchy_recovery'] = hierarchy_trace
    missing = raw.get('missing', [])
    if not isinstance(missing, list) or any(not isinstance(item, str) for item in missing):
        raise ContractError('Missing evidence descriptions must be strings')
    diagnosis = ' '.join(list(issues) + missing)
    table_recovery = []
    if re.search(r'\b(?:table|cell|header|unit|magnitude)\b', diagnosis, re.I):
        by_id = {packet.id: packet for packet in packets}
        facts = raw.get('facts', [])
        if not isinstance(facts, list):
            raise ContractError('Invalid incomplete operand list')
        pages = []
        for fact in facts:
            packet = by_id.get(fact.get('evidence_id'))
            if packet and packet.page:
                pages.append((packet.doc_id, packet.page))
        for doc_id, page in list(dict.fromkeys(pages))[:2]:
            key = (doc_id, page, corpus.documents[doc_id]['source_sha256'])
            if key not in table_cache:
                table_cache[key] = await asyncio.to_thread(corpus.recover_tables, doc_id, page)
            tables = table_cache[key]
            extra.extend(tables)
            table_recovery.append({'doc_id': doc_id, 'page': page,
                                   'evidence_ids': [packet.id for packet in tables]})
    trace['targeted_original_page_tables'] = table_recovery
    trace['diagnosis'] = diagnosis
    if question_page_recovery:
        combined = list({packet.id: packet for packet in packets + extra}.values())
        selected, page_trace = await recover_question_pages(pipeline, question, corpus, raw, combined,
            prompt_builder=prompt_builder, request_check=request_check, scope_operand_selection=scope_operand_selection)
        # Rank the hierarchy complement before the unbounded native expansion.
        # The final shared packer still authenticates budget/request limits.
        extra = selected + extra
        trace['question_page_recovery'] = page_trace
    return extra, trace


async def recover_source_hierarchy(pipeline, question, corpus, raw, packets):
    from wattbot.corpus.store import clean
    from wattbot.retrieval.source_selection import RATE_RANGE, rate_requirements
    by_id = {packet.id: packet for packet in packets}
    document_ids = []
    for fact in raw.get('facts', []):
        packet = by_id.get(fact.get('evidence_id'))
        if packet:
            document_ids.append(packet.doc_id)
    requirements = {(Decimal(item['lower']), Decimal(item['upper'])) for item in rate_requirements(question)}
    if not requirements:
        raise ContractError('Native scoped hierarchy recovery requires an explicit question rate')
    evidence, traces = [], []
    for doc_id in list(dict.fromkeys(document_ids))[:2]:
        pending, visited, selected = deque([doc_id]), set(), []
        while pending and len(visited) < 2048 and len(selected) < 4:
            identifier = pending.popleft()
            if identifier in visited:
                continue
            visited.add(identifier)
            node = await pipeline.store.get_node(identifier)
            if node.metadata.get('document_id') != doc_id:
                raise ContractError('Native hierarchy crossed document identity')
            if node.kind.value == 'paragraph':
                ranges = {(Decimal(match[1]), Decimal(match[2])) for match in RATE_RANGE.finditer(clean(node.text))}
                if requirements <= ranges:
                    selected.append(node.node_id)
                    context = await pipeline.store.get_context(node.node_id, parent_depth=1, child_depth=0)
                    evidence.extend({'doc_id': doc_id, 'node_id': context_node.node_id,
                        'text': context_node.text, 'page': context_node.metadata.get('page'),
                        'metadata': context_node.metadata} for context_node in context)
            elif node.kind.value in {'document', 'section'}:
                pending.extend(node.child_ids)
        traces.append({'doc_id': doc_id, 'visited_native_nodes': len(visited),
            'selected_native_paragraphs': selected, 'bounded_traversal_incomplete': bool(pending),
            'selection': 'Exact question rate in original native paragraph; source document from failed proof, never gold'})
    return native_packets({'evidence': evidence}, corpus), traces
