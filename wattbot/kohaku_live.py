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

from .backbone_protocol import KOHAKU_COMMIT, reference_pin
from .common import file_hash, workspace_path
from .contracts import ContractError
from .paperqa_agent import NativeTrace
from .storage import save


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
    from .corpus import Corpus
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


def pipeline(root, reference, index, budget, limits, question_id):
    module = upstream(reference)
    from kohakurag.datastore import KVaultNodeStore
    from kohakurag.llm import OpenAIChatModel
    from kohakurag.pipeline import RAGPipeline
    from openai.types.chat import ChatCompletion
    # OpenAI-compatible endpoint is an upstream-supported backend. The real key
    # remains in the process environment; never serialize either client.
    def chat(system):
        client = OpenAIChatModel(model=limits.model,
            api_key=os.environ['OPENROUTER_API_KEY'], base_url='https://openrouter.ai/api/v1',
            system_prompt=system, max_retries=3, max_concurrent=1)
        async def create(**kwargs):
            raw = await asyncio.to_thread(budget.call, 'kohaku_source_native', question_id,
                limits, kwargs, pricing_verified=True)
            return ChatCompletion.model_validate(raw)
        client._client.chat.completions.create = create
        return client
    embedder = native_embedder(root, reference)
    store = KVaultNodeStore(index / 'native.db', dimensions=embedder.dimension)
    return module, RAGPipeline(store=store, embedder=embedder,
        chat_model=chat(module.ANSWER_SYSTEM_PROMPT),
        planner=module.LLMQueryPlanner(chat(module.PLANNER_SYSTEM_PROMPT), max_queries=3),
        top_k=16, deduplicate_retrieval=True, rerank_strategy='frequency',
        parent_depth=1, child_depth=0, snippet_dedup='none', bm25_top_k=0)


async def answer(module, pipeline, question, *, task_contract=''):
    result = await pipeline.run_qa(question.question, system_prompt=module.ANSWER_SYSTEM_PROMPT +
        ('\n\nTask serialization contract: ' + task_contract if task_contract else ''),
        user_template=module.USER_PROMPT_TEMPLATE, additional_info={'answer_unit': question.answer_unit})
    # Preserve native parsing, but operational malformed JSON may not silently
    # become scientific NA at the task adapter boundary.
    from .llm_io import json_object
    raw = json_object(result.raw_response[result.raw_response.index('{'):result.raw_response.rindex('}') + 1])
    if not {'answer_value', 'ref_id', 'explanation'} <= set(raw):
        raise ContractError('Malformed native Kohaku answer; not an abstention')
    parsed = result.answer
    value = parsed.answer_value
    refs = parsed.ref_id
    evidence = [{'doc_id': s.metadata['document_id'], 'node_id': s.node_id, 'text': s.text,
                 'page': s.metadata.get('page'), 'metadata': s.metadata}
                for s in result.retrieval.snippets]
    valid = {s.metadata['document_id'] for s in result.retrieval.snippets}
    if value.strip().lower() in {'', 'is_blank', 'na', 'n/a'}:
        value, refs = 'is_blank', []
    elif not refs or not set(refs) <= valid:
        raise ContractError('Kohaku citations are not retrieved original document IDs')
    return {'id': question.id, 'status': 'abstain' if value == 'is_blank' else 'answer',
        'submission': {'id': question.id, 'answer_value': value, 'answer_unit': question.answer_unit,
            'ref_id': 'is_blank' if value == 'is_blank' else json.dumps(refs),
            'explanation': parsed.explanation or 'Native Kohaku scientific abstention'},
        'evidence': evidence, 'native_answer': asdict(parsed),
        'retrieval_queries': result.retrieval.question, 'prompt': result.prompt,
        'raw_response': result.raw_response}
