"""Pinned KohakuRAG ingestion and live answering through its original source."""
from __future__ import annotations

import asyncio
from dataclasses import asdict
from functools import partial
import importlib.util
import json
import os
from pathlib import Path
import sys
import time

from wattbot.native.backbone_protocol import KOHAKU_COMMIT, reference_pin
from wattbot.common import file_hash, workspace_path
from wattbot.contracts import ContractError
from wattbot.native.paperqa_agent import NativeTrace
from wattbot.storage import save


NATIVE_QUESTION_ALIGNMENT_CONTRACT = (
    'Answer the requested slot only. Match entity and measurement scope; preserve inequality, '
    'approximation, range qualifiers, and requested pair order. For comparisons, state the relation '
    'only when the provided context supports it. Keep answer_value minimal and put reasoning in '
    'explanation. Cite only context document IDs used as evidence. If essential evidence is missing '
    'or ambiguous, abstain.'
)

NATIVE_ANSWER_CONTRACT_CLARITY_V1 = (
    'Answer-field contract: answer_unit specifies a measurement unit only. If it is "is_blank", '
    'no unit applies: do not treat this as abstention or explain/convert a unit. Give a supported '
    'unitless answer in answer_value. Use answer_value="is_blank" only when the '
    'substantive answer is unsupported by the provided context.'
)


def upstream(reference):
    reference_pin(reference, KOHAKU_COMMIT)
    sys.path.insert(0, str(reference / 'src'))
    name = '_wattbot_pinned_kohaku_answer'
    spec = importlib.util.spec_from_file_location(name, reference / 'scripts/wattbot_answer.py')
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def native_embedder(root, reference):
    upstream(reference)
    from kohakurag.embeddings import JinaEmbeddingModel
    import torch
    torch.set_num_threads(4)
    asset = json.loads((root / 'outputs/research/backbone_duel_20261114/jina_snapshot.json').read_text())
    snapshot = workspace_path(root, asset['snapshot'])
    if not snapshot.is_dir():
        raise ContractError('Pinned Jina snapshot is unavailable; no implicit model download')
    model = JinaEmbeddingModel(model_name=str(snapshot), device='cpu')
    model._ensure_model()
    # The upstream constructor's batch_size argument is documented as unused.
    # Configure the original Jina encode implementation to bound CPU activation
    # memory. No weights, pooling, task, ordering or parent propagation change.
    model._model.encode = partial(model._model.encode, batch_size=8)
    return model


def segment_oversized_pdf_leaves(payload, tokenizer):
    """Split only PDF leaves exceeding Jina's window; retain exact source text.

    PDF diagrams can lack sentence punctuation over an entire page. Keep the
    native page/paragraph unchanged and represent such a leaf as contiguous
    source fragments, never decoded/reconstructed token strings. This is a
    disclosed parsing deviation, not an embedding configuration change.
    """
    from kohakurag.types import SentencePayload
    repairs = []
    window = int(tokenizer.init_kwargs.get('model_max_length', 8192))
    for section in payload.sections or []:
        for paragraph in section.paragraphs:
            revised = []
            cursor = 0
            for sentence_index, sentence in enumerate(paragraph.sentences or []):
                original = sentence.text
                start = paragraph.text.find(original, cursor)
                if start < 0:
                    raise ContractError('PDF sentence lacks exact source offsets')
                cursor = start + len(original)
                count = len(tokenizer.encode(original, add_special_tokens=True))
                if count <= window:
                    revised.append(sentence)
                    continue
                fragments = []
                offset = 0
                while offset < len(original):
                    # Bound tokens using the unchanged native tokenizer; binary
                    # search over character offsets preserves every character.
                    low, high = offset + 1, min(len(original), offset + 4096)
                    end = low
                    while low <= high:
                        middle = (low + high) // 2
                        if len(tokenizer.encode(original[offset:middle], add_special_tokens=True)) <= 1024:
                            end, low = middle, middle + 1
                        else:
                            high = middle - 1
                    boundary = original.rfind('\n', offset, end)
                    if boundary > offset and end < len(original):
                        end = boundary + 1
                    text = original[offset:end]
                    assert text and len(tokenizer.encode(text, add_special_tokens=True)) <= 1024
                    fragments.append(text)
                    revised.append(SentencePayload(text=text, metadata=dict(sentence.metadata,
                        source_fragment=True, original_sentence_index=sentence_index,
                        paragraph_char_start=start + offset, paragraph_char_end=start + end)))
                    offset = end
                if ''.join(fragments) != original:
                    raise ContractError('Source fragmentation changed original PDF text')
                repairs.append({'page': paragraph.metadata['page'], 'original_tokens': count,
                    'original_chars': len(original), 'fragments': len(fragments),
                    'paragraph_char_start': start, 'paragraph_char_end': cursor})
            if paragraph.sentences is not None:
                paragraph.sentences = revised
    return repairs


async def prepare(root: Path, reference: Path, output: Path):
    from wattbot.corpus.store import Corpus
    module = upstream(reference)
    from kohakurag.indexer import DocumentIndexer
    from kohakurag.pdf_utils import pdf_to_document_payload
    from kohakurag.datastore import KVaultNodeStore
    corpus = Corpus.load(root)
    output.mkdir(parents=True, exist_ok=True)
    (output / 'documents').mkdir(exist_ok=True)
    embedder = native_embedder(root, reference)
    store = KVaultNodeStore(output / 'native.db', dimensions=embedder.dimension)
    indexer = DocumentIndexer(embedding_model=embedder, paragraph_embedding_mode='averaged')
    start = time.perf_counter()
    trace = NativeTrace()
    previous = sys.getprofile()
    sys.setprofile(trace.profile)
    try:
        for i, (doc_id, metadata) in enumerate(sorted(corpus.documents.items()), 1):
            checkpoint = output / 'documents' / (doc_id + '.json')
            if checkpoint.exists():
                if json.loads(checkpoint.read_text())['pdf_sha256'] != metadata['source_sha256']:
                    raise ContractError('Kohaku existing source checkpoint differs')
                continue
            pdf = root / 'data/papers' / (doc_id + '.pdf')
            if file_hash(pdf) != metadata['source_sha256']:
                raise ContractError('Original PDF fingerprint differs')
            from pypdf import apply_configuration
            with apply_configuration(stream_parsing_work_maximum_count=10_000_000):
                payload = pdf_to_document_payload(pdf, doc_id=doc_id,
                    title=metadata.get('title', doc_id), metadata={'source_sha256': metadata['source_sha256']})
            repairs = segment_oversized_pdf_leaves(payload, embedder._model.roberta.tokenizer)
            save(output / (doc_id + '.parse_receipt.json'), {'doc_id': doc_id,
                'source_sha256': metadata['source_sha256'], 'source_fragmentation': repairs,
                'embedding_configuration_changed': False})
            print(f'Kohaku parsed {doc_id}: {len(repairs)} oversized source leaves segmented', flush=True)
            # Add provenance only, retaining the upstream paragraph/sentence text
            # and native PDF hierarchy. Image metadata captions remain identified.
            for section in payload.sections or []:
                for paragraph in section.paragraphs:
                    paragraph.metadata['source_sha256'] = metadata['source_sha256']
                    for sentence in paragraph.sentences or []:
                        sentence.metadata.update(page=paragraph.metadata['page'],
                            source_sha256=metadata['source_sha256'],
                            attachment_type=paragraph.metadata.get('attachment_type', 'text'))
                        if paragraph.metadata.get('attachment_type') != 'image' and sentence.text not in paragraph.text:
                            raise ContractError('Native sentence is not an original paragraph substring')
            nodes = await indexer.index(payload)
            await store.upsert_nodes(nodes)
            restored = await store.get_node(doc_id)
            if restored.text != payload.text:
                raise ContractError('KohakuVault changed original document text')
            save(checkpoint, {'doc_id': doc_id, 'pdf_sha256': metadata['source_sha256'],
                'nodes': len(nodes), 'sections': len(payload.sections or []),
                'source_fragmentation': repairs,
                'elapsed_seconds': time.perf_counter() - start})
            print(f'Kohaku native ingestion [{i}/122] {doc_id}: {len(nodes)} nodes', flush=True)
        save(output / 'manifest.json', {'upstream_commit': KOHAKU_COMMIT,
            'documents': len(corpus.documents), 'embedding_dimension': embedder.dimension,
            'embedding': 'jinaai/jina-embeddings-v3', 'paragraph_mode': 'averaged',
            'pypdf_stream_parsing_work_maximum_count': 10_000_000,
            'corpus_fingerprint': corpus.fingerprint, 'trace': trace.receipt(),
            'elapsed_seconds': time.perf_counter() - start,
            'deviations': ['CPU Jina encode batch size 8 for activation memory; first preserved document used batch size 1',
                'Native pypdf page/paragraph text retained; leaves exceeding tokenizer window split into exact source fragments with paragraph offsets; see parse receipts',
                'No image pixels sent to generation; native image metadata captions are not figure values']})
    finally:
        sys.setprofile(previous)


def budgeted_chat_model(budget, limits, question_id, candidate, *,
                        max_retries=3, before_dispatch=None, system_prompt=None):
    """Build the pinned upstream chat adapter with caller-scoped accounting.

    Defaults preserve the existing Kohaku execution contract. Experiments may
    opt into a distinct ledger tag, zero retries, and a pre-dispatch guard.
    """
    from kohakurag.llm import OpenAIChatModel
    from openai.types.chat import ChatCompletion

    client = OpenAIChatModel(model=limits.model,
        api_key=os.environ['OPENROUTER_API_KEY'], base_url='https://openrouter.ai/api/v1',
        system_prompt=system_prompt, max_retries=max_retries, max_concurrent=1)

    async def create(**kwargs):
        if before_dispatch is not None:
            before_dispatch(kwargs)
        current_question = question_id() if callable(question_id) else question_id
        current_candidate = candidate() if callable(candidate) else candidate
        raw = await asyncio.to_thread(budget.call, current_candidate, current_question,
            limits, kwargs, pricing_verified=True)
        return ChatCompletion.model_validate(raw)

    client._client.chat.completions.create = create
    return client


def pipeline(root, reference, index, budget, limits, question_id, *,
             answer_candidate='kohaku_source_native', planner_candidate=None,
             planner_limits=None, max_retries=3):
    module = upstream(reference)
    from kohakurag.datastore import KVaultNodeStore
    from kohakurag.pipeline import RAGPipeline
    planner_candidate = planner_candidate or answer_candidate
    # OpenAI-compatible endpoint is an upstream-supported backend. The real key
    # remains in the process environment; never serialize either client.
    answer_chat = budgeted_chat_model(budget, limits, question_id, answer_candidate,
        max_retries=max_retries, system_prompt=module.ANSWER_SYSTEM_PROMPT)
    planner_chat = budgeted_chat_model(budget, planner_limits or limits, question_id, planner_candidate,
        max_retries=max_retries, system_prompt=module.PLANNER_SYSTEM_PROMPT)
    embedder = native_embedder(root, reference)
    store = KVaultNodeStore(index / 'native.db', dimensions=embedder.dimension)
    return module, RAGPipeline(store=store, embedder=embedder,
        chat_model=answer_chat,
        planner=module.LLMQueryPlanner(planner_chat, max_queries=3),
        top_k=16, deduplicate_retrieval=True, rerank_strategy='frequency',
        parent_depth=1, child_depth=0, snippet_dedup='none', bm25_top_k=0)


def _canonicalize_retrieved_citations(refs, snippets, authenticated_node_documents=None):
    """Validate citations against retrieved evidence, optionally mapping exact authenticated nodes.

    Document IDs remain unchanged. Node IDs are accepted only when the exact ID
    is in the retrieved packet and an independent authentication receipt maps it
    uniquely to the same document ID.
    """
    valid_documents = set()
    retrieved_node_documents = {}
    node_conflicts = set()
    for snippet in snippets:
        metadata = getattr(snippet, 'metadata', None) or {}
        doc_id = metadata.get('document_id')
        node_id = getattr(snippet, 'node_id', None)
        if not isinstance(doc_id, str) or not doc_id.strip():
            continue
        valid_documents.add(doc_id)
        if isinstance(node_id, str) and node_id:
            prior = retrieved_node_documents.get(node_id)
            if prior is not None and prior != doc_id:
                node_conflicts.add(node_id)
            else:
                retrieved_node_documents[node_id] = doc_id

    authenticated_node_documents = authenticated_node_documents or {}
    canonical = []
    mappings = []
    for raw_id in refs:
        if not isinstance(raw_id, str) or not raw_id:
            raise ContractError('Kohaku citation is not a nonempty string')
        if raw_id in valid_documents:
            doc_id, kind = raw_id, 'document_id'
        else:
            retrieved_doc = retrieved_node_documents.get(raw_id)
            authenticated_doc = authenticated_node_documents.get(raw_id)
            if (raw_id in node_conflicts or retrieved_doc is None or
                    authenticated_doc is None or retrieved_doc != authenticated_doc or
                    authenticated_doc not in valid_documents):
                raise ContractError('Kohaku citation is not a retrieved document ID or uniquely authenticated node ID')
            doc_id, kind = authenticated_doc, 'authenticated_node_id'
        if doc_id not in canonical:
            canonical.append(doc_id)
        mappings.append({'raw_id': raw_id, 'canonical_document_id': doc_id, 'kind': kind})
    return canonical, {'raw_citation_ids': list(refs),
        'canonical_document_ids': canonical, 'mappings': mappings}


def _serialize_native_result(question, result, *, allow_authenticated_node_citations=False,
                              authenticated_node_documents=None):
    from wattbot.generation.llm_io import json_object
    raw_text = result.raw_response
    raw = json_object(raw_text[raw_text.index('{'):raw_text.rindex('}') + 1])
    if not {'answer_value', 'ref_id', 'explanation'} <= set(raw):
        raise ContractError('Malformed native Kohaku answer; not an abstention')
    parsed = result.answer
    value = parsed.answer_value
    raw_ref_value = raw.get('ref_id', [])
    if isinstance(raw_ref_value, str):
        raw_refs = [raw_ref_value]
    elif isinstance(raw_ref_value, list) and all(isinstance(x, str) for x in raw_ref_value):
        raw_refs = list(raw_ref_value)
    else:
        raise ContractError('Kohaku citations must be a string or list of strings')
    evidence = [{'doc_id': s.metadata['document_id'], 'node_id': s.node_id, 'text': s.text,
                 'page': s.metadata.get('page'), 'metadata': s.metadata}
                for s in result.retrieval.snippets]
    valid_documents = {s.metadata['document_id'] for s in result.retrieval.snippets
                       if isinstance((s.metadata or {}).get('document_id'), str)}
    if value.strip().lower() in {'', 'is_blank', 'na', 'n/a'}:
        value, refs = 'is_blank', []
        citation_audit = {'raw_citation_ids': raw_refs, 'canonical_document_ids': [], 'mappings': []}
    elif allow_authenticated_node_citations:
        refs, citation_audit = _canonicalize_retrieved_citations(raw_refs,
            result.retrieval.snippets, authenticated_node_documents)
        if not refs:
            raise ContractError('Nonblank native answer has no valid retrieved citation')
    else:
        refs = raw_refs
        if not refs or not set(refs) <= valid_documents:
            raise ContractError('Kohaku citations are not retrieved original document IDs')
        citation_audit = {'raw_citation_ids': raw_refs, 'canonical_document_ids': refs,
            'mappings': [{'raw_id': ref, 'canonical_document_id': ref, 'kind': 'document_id'}
                         for ref in raw_refs]}
    output = {'id': question.id, 'status': 'abstain' if value == 'is_blank' else 'answer',
        'submission': {'id': question.id, 'answer_value': value, 'answer_unit': question.answer_unit,
            'ref_id': 'is_blank' if value == 'is_blank' else json.dumps(refs),
            'explanation': parsed.explanation or 'Native Kohaku scientific abstention'},
        'evidence': evidence, 'native_answer': asdict(parsed),
        'citation_audit': citation_audit,
        'retrieval_queries': result.retrieval.question, 'prompt': result.prompt,
        'raw_response': raw_text}
    trace = getattr(result, 'native_evidence_trace', None)
    if trace is not None:
        output['native_evidence_trace'] = trace
    return output


async def answer(module, pipeline, question, *, task_contract='', retrieval_override=None,
                 allow_authenticated_node_citations=False, authenticated_node_documents=None,
                 raw_response_override=None):
    if raw_response_override is not None and retrieval_override is None:
        raise ContractError('Archived native response replay requires its frozen retrieval packet')
    context_mode = getattr(pipeline, '_wattbot_native_context_mode', 'baseline')
    if context_mode == 'baseline' and retrieval_override is None:
        # Keep the submitted Kohaku generation route byte-for-byte unchanged
        # unless an isolated evidence-first profile explicitly opts in.
        result = await pipeline.run_qa(question.question, system_prompt=native_answer_system_prompt(
            module, task_contract=task_contract),
            user_template=module.USER_PROMPT_TEMPLATE, additional_info={'answer_unit': question.answer_unit})
        evidence_trace = None
    elif context_mode in {'baseline', 'source_locators_v1'}:
        from types import SimpleNamespace
        from hashlib import sha256
        retrieval = retrieval_override or await pipeline.retrieve(question.question)
        system, prompt, context = render_native_prompt(module, question, retrieval,
            context_mode=context_mode, task_contract=task_contract)
        raw = (raw_response_override if raw_response_override is not None else
               await pipeline._chat.complete(prompt, system_prompt=system))
        parsed = pipeline._parse_structured_response(raw)
        result = SimpleNamespace(answer=parsed, retrieval=retrieval, raw_response=raw, prompt=prompt)
        reranked_matches = getattr(retrieval, 'matches', ()) or ()
        evidence_trace = {'mode': context_mode, 'snippet_count': len(retrieval.snippets),
            'reranked_match_count': len(reranked_matches),
            'reranked_match_ids': [str(match.node.node_id) for match in reranked_matches],
            'context_snippet_ids': [str(s.node_id) for s in retrieval.snippets],
            'context_utf8_bytes': len(context.encode('utf-8')),
            'snippets': [{'node_id': str(s.node_id),
                'doc_id': str((s.metadata or {}).get('document_id', 'unknown')),
                'page': (s.metadata or {}).get('page'),
                'attachment_type': (s.metadata or {}).get('attachment_type'),
                'source_sha256': (s.metadata or {}).get('source_sha256'),
                'text_sha256': sha256(s.text.encode('utf-8')).hexdigest(),
                'original_text_in_prompt': s.text.strip() in prompt, 'truncated': False}
                for s in retrieval.snippets]}
        evidence_trace['excluded_context_snippet_ids'] = [
            item['node_id'] for item in evidence_trace['snippets'] if not item['original_text_in_prompt']]
    else:
        raise ContractError('Unknown native evidence context mode')
    if evidence_trace is not None:
        result.native_evidence_trace = evidence_trace
    return _serialize_native_result(question, result,
        allow_authenticated_node_citations=allow_authenticated_node_citations,
        authenticated_node_documents=authenticated_node_documents)


def render_native_prompt(module, question, retrieval, *, context_mode='baseline', task_contract=''):
    """Build the existing native user/system prompt from a fixed retrieval result.

    Shared-retrieval experiments call this before dispatch to compare and bound
    every arm, then pass the same retrieval object to ``answer``. The default
    production route (``answer`` without an override) remains on run_qa.
    """
    if context_mode not in {'baseline', 'source_locators_v1'}:
        raise ContractError('Unknown native evidence context mode')
    additional = {'answer_unit': question.answer_unit}
    system = native_answer_system_prompt(module, task_contract=task_contract)
    if context_mode == 'baseline':
        from kohakurag.pipeline import PromptTemplate, format_snippets
        context = format_snippets(retrieval.snippets)
        prompt = PromptTemplate(system_prompt=system, user_template=module.USER_PROMPT_TEMPLATE,
            additional_info=additional).render(question=question.question, snippets=retrieval.snippets)
    else:
        context = render_source_locator_context(retrieval.snippets)
        prompt = module.USER_PROMPT_TEMPLATE.format(question=question.question,
            context=context, additional_info_json=json.dumps(additional, ensure_ascii=False),
            additional_info=additional)
    return system, prompt, context


def native_answer_system_prompt(module, *, task_contract=''):
    """Return the frozen native system prompt plus one explicit opt-in contract."""
    return module.ANSWER_SYSTEM_PROMPT + ('\n\nTask serialization contract: ' + task_contract
        if task_contract else '')


def render_source_locator_context(snippets):
    """Render native snippet text unchanged with its existing source locators."""
    blocks = []
    for snippet in snippets:
        metadata = snippet.metadata or {}
        doc_id = str(metadata.get('document_id', 'unknown'))
        fields = [f'ref_id={doc_id}']
        page = metadata.get('page')
        if isinstance(page, int) and page > 0:
            fields.append(f'page={page}')
        if snippet.node_id:
            fields.append(f'node={snippet.node_id}')
        section = metadata.get('section_id')
        if isinstance(section, str) and section:
            fields.append(f'section={section}')
        kind = metadata.get('attachment_type') or metadata.get('content_type')
        if isinstance(kind, str) and kind:
            fields.append(f'content_type={kind}')
        blocks.append('[' + ' '.join(fields) + '] ' + snippet.text.strip())
    return '\n---\n'.join(blocks)
