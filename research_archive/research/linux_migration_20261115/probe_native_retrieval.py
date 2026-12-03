from __future__ import annotations

import argparse
import asyncio
from dataclasses import asdict
import json
import os
from pathlib import Path
import shutil
import socket
import sys
import time

ROOT = Path(__file__).resolve().parents[3]
OUTPUT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

os.environ.update({
    'CUDA_VISIBLE_DEVICES': '', 'HF_HUB_OFFLINE': '1', 'TRANSFORMERS_OFFLINE': '1',
    'HF_HUB_DISABLE_TELEMETRY': '1', 'LITELLM_LOCAL_MODEL_COST_MAP': 'True',
    'HF_HOME': str(ROOT / 'data/phase2/models/hf_native'),
    'HF_HUB_CACHE': str(ROOT / 'data/phase2/models/hf_native/hub'),
    'HF_MODULES_CACHE': str(ROOT / 'data/phase2/models/hf_native/modules'),
    'PQA_HOME': str(OUTPUT / 'paperqa_local_home'),
    'OMP_NUM_THREADS': '4', 'MKL_NUM_THREADS': '4', 'TOKENIZERS_PARALLELISM': 'false',
})


def denied(*args, **kwargs):
    raise RuntimeError('Network disabled for offline migration probes')


socket.socket.connect = denied
socket.socket.connect_ex = denied

from wattbot.common import file_hash, workspace_path
from wattbot.corpus import Corpus
from wattbot.paperqa_agent import NativeTrace


def save(name, value):
    with (OUTPUT / name).open('x', encoding='utf-8') as stream:
        json.dump(value, stream, indent=2, allow_nan=False)
        stream.write('\n')


async def kohaku():
    from wattbot.kohaku_live import native_embedder

    reference = OUTPUT / 'upstream/kohaku'
    database = ROOT / 'outputs/research/backbone_duel_20261114/kohaku_index/native.db'
    original = file_hash(database)
    wal = database.with_name(database.name + '-wal')
    if wal.exists() and wal.stat().st_size:
        raise RuntimeError('Nonempty WAL requires a consistent backup before probing')
    scratch = OUTPUT / 'kohaku_retrieval_copy'
    scratch.mkdir(exist_ok=False)
    target = scratch / 'native.db'
    shutil.copyfile(database, target)
    assert file_hash(target) == original
    start = time.perf_counter()
    model = native_embedder(ROOT, reference)
    model_load_seconds = time.perf_counter() - start
    from kohakurag.datastore import KVaultNodeStore
    from kohakurag.pipeline import RAGPipeline, SimpleQueryPlanner
    from kohakurag.types import NodeKind

    store = KVaultNodeStore(target, table_prefix='rag_nodes', dimensions=1024)
    corpus = Corpus.load(ROOT)
    config = {'top_k': 16, 'deduplicate_retrieval': True, 'rerank_strategy': 'frequency',
              'parent_depth': 1, 'child_depth': 0, 'snippet_dedup': 'none', 'bm25_top_k': 0}
    pipeline = RAGPipeline(store=store, embedder=model, planner=SimpleQueryPlanner(), **config)
    trace = NativeTrace()
    queries = []
    old_profile = sys.getprofile()
    try:
        sys.setprofile(trace.profile)
        for query in ('water consumption',
                      'CPU versus GPU energy consumption for large language model inference'):
            started = time.perf_counter()
            result = await pipeline.retrieve(query)
            seconds = time.perf_counter() - started
            assert len(result.matches) == 16 and result.snippets
            for match in result.matches:
                assert match.node.kind in {NodeKind.SENTENCE, NodeKind.PARAGRAPH}
            for snippet in result.snippets:
                node = await store.get_node(snippet.node_id)
                assert snippet.text == node.text and snippet.metadata == node.metadata
                doc_id = snippet.metadata['document_id']
                document = await store.get_node(doc_id)
                assert document.metadata['source_sha256'] == corpus.documents[doc_id]['source_sha256']
                assert int(snippet.metadata['page']) >= 1
            queries.append({'query': query, 'seconds': seconds,
                            'matches': [{'node_id': match.node.node_id, 'score': float(match.score),
                                         'metadata': match.node.metadata, 'text': match.node.text}
                                        for match in result.matches],
                            'snippets': [asdict(snippet) for snippet in result.snippets]})
    finally:
        sys.setprofile(old_profile)
        store._executor.shutdown(wait=True)
        model._executor.shutdown(wait=True)
        assert file_hash(database) == original
    return {'upstream_commit': 'f3d27c8d24616b75508795766355632640979e5b',
            'embedding_dimension': model.dimension, 'device': 'cpu',
            'model_load_seconds': model_load_seconds, 'retrieval_configuration': config,
            'queries': queries, 'original_database_sha256': original,
            'original_database_unchanged': True, 'trace': trace.receipt(),
            'limitations': ['SimpleQueryPlanner is an offline index probe, not historical LLM planning',
                            'No answer generation, recovery, or accuracy measurement',
                            'Corpus-content probes do not establish supporting-passage recall']}


async def paperqa():
    from wattbot.paperqa_runtime import installed_source_check
    from wattbot.paperqa_sources import PaperQASource
    from paperqa import Settings
    from paperqa.agents.search import get_directory_index

    reference = OUTPUT / 'upstream/paperqa'
    source_check = installed_source_check(reference)
    boundary = ROOT / 'outputs/research/paperqa_native_boundary_20261114/native/native_boundary.json'
    prior = json.loads(boundary.read_text())
    directory = workspace_path(ROOT, prior['settings']['agent']['index']['index_directory'])
    name = prior['settings']['agent']['index']['name']
    assert (directory / name / 'index/meta.json').is_file()
    scratch = OUTPUT / 'paperqa_retrieval_copy'
    scratch.mkdir(exist_ok=False)
    copied = scratch / 'tantivy'
    shutil.copytree(directory, copied)
    settings = Settings(parsing={'defer_embedding': True}, agent={
        'rebuild_index': False, 'index': {'name': name, 'index_directory': str(copied),
        'paper_directory': str(ROOT / 'data/papers'), 'sync_with_paper_directory': False}})
    corpus = Corpus.load(ROOT)
    trace = NativeTrace()
    old_profile = sys.getprofile()
    queries = []
    try:
        sys.setprofile(trace.profile)
        index = await get_directory_index(settings=settings, build=False)
        assert await index.count == 122
        for query in ('water consumption', 'model training'):
            started = time.perf_counter()
            results = await index.query(query, top_n=8, field_subset=['body', 'title'])
            seconds = time.perf_counter() - started
            assert results
            sources = []
            for collection in results:
                for text in collection.texts:
                    source = PaperQASource.from_upstream(text)
                    packet = source.packet()
                    original = corpus.packet(source.name)
                    assert packet.source_sha256 == corpus.documents[source.doc_id]['source_sha256']
                    assert source.original_text == original.text and source.page == original.page
                    sources.append({'doc_id': source.doc_id, 'source_id': source.name,
                                    'page': source.page, 'source_digest': source.source_digest})
            queries.append({'query': query, 'seconds': seconds, 'matched_documents': len(results),
                            'restored_chunks': len(sources), 'sources': sources})
    finally:
        sys.setprofile(old_profile)
    return {'installed_source_check': source_check, 'indexed_documents': 122,
            'queries': queries, 'all_returned_source_texts_pages_and_hashes_match_corpus': True,
            'build': False, 'trace': trace.receipt(),
            'limitations': ['Native document search; no agent planning or evidence scoring',
                            'Corpus-content probes do not establish supporting-passage recall']}


async def control():
    from wattbot.retrieval import HybridSearch

    corpus = Corpus.load(ROOT)
    started = time.perf_counter()
    search = HybridSearch(ROOT, mode='hybrid-rerank', depth=16, rerank_pairs=16)
    load_seconds = time.perf_counter() - started
    queries = []
    for query in ('water consumption', 'model training'):
        started = time.perf_counter()
        results = search.one(query)
        seconds = time.perf_counter() - started
        assert results
        sources = []
        for hit in results:
            packet = corpus.packet(hit['chunk_id'])
            assert packet.doc_id == hit['doc_id'] and packet.text == hit['text']
            sources.append({'doc_id': packet.doc_id, 'source_id': packet.id,
                            'page': packet.page, 'source_sha256': packet.source_sha256})
        queries.append({'query': query, 'seconds': seconds, 'sources': sources})
    return {'configuration': search.fingerprint, 'model_load_seconds': load_seconds,
            'queries': queries, 'all_returned_texts_match_original_chunks': True,
            'limitations': ['Bounded corpus-content smoke probe, not historical full-depth comparison',
                            'No generation or accuracy measurement']}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('candidate', choices=['kohaku', 'paperqa', 'control', 'paperqa_agent'])
    candidate = parser.parse_args().candidate
    name = candidate + '_linux_retrieval.json'
    if (OUTPUT / name).exists():
        raise RuntimeError('Probe receipt exists; never overwrite completed work')
    import psutil
    import torch
    torch.set_num_threads(4)
    started = time.perf_counter()
    if candidate == 'paperqa_agent':
        from wattbot.paperqa_agent import offline_check
        result = offline_check(ROOT, OUTPUT / 'paperqa_agent_wiring', OUTPUT / 'upstream/paperqa',
                               ROOT / 'outputs/research/paperqa_native_boundary_20261114/native')
    else:
        result = asyncio.run({'kohaku': kohaku, 'paperqa': paperqa, 'control': control}[candidate]())
    result.update({'elapsed_seconds': time.perf_counter() - started,
                   'process_memory': psutil.Process().memory_info()._asdict(),
                   'torch': torch.__version__, 'python': sys.version,
                   'cuda_used': False, 'network_disabled': True, 'paid_api_calls': 0,
                   'indexes_rebuilt': 0, 'accuracy_measured': False})
    save(name, result)
    print(json.dumps({'candidate': candidate, 'receipt': str(OUTPUT / name),
                      'seconds': result['elapsed_seconds'], 'paid_api_calls': 0}), flush=True)


if __name__ == '__main__':
    main()
