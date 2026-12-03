"""Offline native-index recovery diagnostics; no generation API calls."""
import asyncio
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import sys

ROOT = Path('E:/WattBot2026')
sys.path.insert(0, str(ROOT))
OUT = ROOT / 'outputs/research/backbone_duel_20261114'
INDEX = OUT / 'kohaku_index'
REFERENCE = Path('E:/ref_repos/KohakuRAG')
os.environ.update(HF_HOME=str(ROOT / 'data/phase2/models/hf_native'),
    HF_HUB_OFFLINE='1', TRANSFORMERS_OFFLINE='1', LITELLM_LOCAL_MODEL_COST_MAP='True')
from wattbot.kohaku_live import upstream
from wattbot.common import file_hash
from wattbot.corpus import Corpus
from wattbot.storage import save
upstream(REFERENCE)


def audit(label, backup=False):
    import numpy as np
    from kohakurag.datastore import KVaultNodeStore
    corpus = Corpus.load(ROOT)
    connection = sqlite3.connect((INDEX / 'native.db').resolve().as_uri() + '?mode=ro', uri=True)
    integrity = connection.execute('pragma integrity_check').fetchall()
    assert integrity == [('ok',)], integrity
    if backup:
        target = INDEX / 'native.pre_resume.backup.db'
        if not target.exists():
            with sqlite3.connect(target) as destination:
                connection.backup(destination)
        print('consistent_backup', target.name, flush=True)
    connection.close()
    store = KVaultNodeStore(INDEX / 'native.db', dimensions=1024)
    keys = [k.decode() if isinstance(k, bytes) else k for k in store._kv.keys()]
    keys.remove(store.META_KEY)
    keyset = set(keys)
    counts = Counter()
    records = {}
    digesters = {}
    inherited_hashes = Counter()
    for i, key in enumerate(sorted(keys)):
        node = store._sync_get_node(key)
        doc_id = node.metadata['document_id']
        counts[doc_id] += 1
        assert node.embedding.shape == (1024,) and np.isfinite(node.embedding).all(), key
        expected_hash = corpus.documents[doc_id]['source_sha256']
        if 'source_sha256' in node.metadata:
            assert node.metadata['source_sha256'] == expected_hash, key
        else:
            assert store._kv[doc_id]['metadata']['source_sha256'] == expected_hash
            inherited_hashes[node.kind.value] += 1
        assert node.parent_id is None or node.parent_id in keyset, key
        assert set(node.child_ids) <= keyset, key
        record = store._kv[key]
        vector, vector_id = store._vectors.get_by_id(record['vector_row_id'])
        assert vector_id == key, key
        digesters.setdefault(doc_id, hashlib.sha256()).update(
            json.dumps(record, sort_keys=True).encode())
        digesters[doc_id].update(node.embedding.tobytes())
        records[key] = (node.parent_id, node.child_ids)
        if node.metadata.get('source_fragment'):
            parent_text = store._kv[node.parent_id]['text']
            assert node.text == parent_text[node.metadata['paragraph_char_start']:node.metadata['paragraph_char_end']]
        if i % 20000 == 0:
            print('audited_nodes', i, flush=True)
    for key, (parent, children) in records.items():
        assert parent is None or key in records[parent][1], key
        assert all(records[c][0] == key for c in children), key
    checkpoints = {p.stem: json.loads(p.read_text()) for p in (INDEX / 'documents').glob('*.json')}
    for doc_id, checkpoint in checkpoints.items():
        assert doc_id in keyset and records[doc_id][0] is None
        assert counts[doc_id] == checkpoint['nodes'], doc_id
        assert file_hash(ROOT / 'data/papers' / (doc_id + '.pdf')) == checkpoint['pdf_sha256']
    assert set(counts) == set(checkpoints), 'Uncheckpointed/partial native document'
    assert len(keys) == store._vectors.count(), 'Orphan/duplicate vector rows'
    result = {'integrity': 'ok', 'pid': os.getpid(), 'documents': len(counts), 'nodes': len(keys),
        'vector_count': store._vectors.count(), 'dimension': 1024,
        'missing': sorted(set(corpus.documents) - set(checkpoints)),
        'hash_inherited_from_root_by_kind': dict(inherited_hashes),
        'document_record_sha256': {k: v.hexdigest() for k, v in digesters.items()},
        'checkpoint_sha256': {k: file_hash(INDEX / 'documents' / (k + '.json')) for k in checkpoints},
        'checked': ['original PDF hashes', 'checkpoint node counts', 'all native vectors finite/1024D',
            'all source hashes', 'all reciprocal parent/child links', 'no uncheckpointed roots', 'no orphan vector rows']}
    save(INDEX / (label + '.json'), result)
    print(json.dumps({k:v for k,v in result.items() if not k.endswith('sha256')}), flush=True)


def diagnose():
    from kohakurag.pdf_utils import pdf_to_document_payload
    from pypdf import apply_configuration
    from transformers import AutoTokenizer
    corpus = Corpus.load(ROOT)
    asset = json.loads((OUT / 'jina_snapshot.json').read_text())
    tokenizer = AutoTokenizer.from_pretrained(asset['snapshot'], trust_remote_code=True)
    result = []
    for doc_id in sorted(corpus.documents):
        if (INDEX / 'documents' / (doc_id + '.json')).exists():
            continue
        meta = corpus.documents[doc_id]
        with apply_configuration(stream_parsing_work_maximum_count=10_000_000):
            payload = pdf_to_document_payload(ROOT / 'data/papers' / (doc_id + '.pdf'),
                doc_id=doc_id, title=meta.get('title', doc_id), metadata={'source_sha256':meta['source_sha256']})
        sentences = [(sec.metadata['page'], s.text) for sec in payload.sections or []
            for p in sec.paragraphs for s in p.sentences or []]
        lengths = [len(tokenizer.encode(t, add_special_tokens=False)) for _,t in sentences]
        entry = {'doc_id': doc_id, 'pages': len(payload.sections), 'sentences': len(sentences),
            'maximum_sentence_tokens': max(lengths), 'over_512': sum(n>512 for n in lengths),
            'longest': [{'page': sentences[i][0], 'tokens': lengths[i], 'chars': len(sentences[i][1]),
                'source_text_prefix': sentences[i][1][:300]} for i in sorted(range(len(lengths)), key=lengths.__getitem__, reverse=True)[:5]]}
        result.append(entry)
        print(json.dumps(entry), flush=True)
    save(INDEX / 'missing_pdf_diagnosis.json', result)


async def reload_query():
    from wattbot.kohaku_live import native_embedder
    from kohakurag.datastore import KVaultNodeStore
    import numpy as np
    corpus = Corpus.load(ROOT)
    model = native_embedder(ROOT, REFERENCE)
    store = KVaultNodeStore(INDEX / 'native.db', dimensions=model.dimension)
    query = 'CPU versus GPU energy consumption for large language model inference'
    vector = (await model.embed([query]))[0]
    assert vector.shape == (1024,) and np.isfinite(vector).all()
    matches = await store.search(vector, k=8)
    assert matches
    rows = []
    for match in matches:
        node = match.node
        doc_id = node.metadata['document_id']
        root = await store.get_node(doc_id)
        assert root.metadata['source_sha256'] == corpus.documents[doc_id]['source_sha256']
        assert node.text == (await store.get_node(node.node_id)).text
        rows.append({'node_id':node.node_id, 'doc_id':doc_id, 'page':node.metadata.get('page'),
            'score':match.score, 'text':node.text, 'source_sha256':root.metadata['source_sha256']})
    save(INDEX / 'fresh_process_retrieval.json', {'pid':os.getpid(), 'python_executable':sys.executable,
        'query':query, 'embedding':'jinaai/jina-embeddings-v3', 'batch_size':8,
        'dimension':1024, 'paid_calls':0, 'matches':rows})
    print('fresh_native_retrieval', [(r['node_id'],r['score']) for r in rows], flush=True)


if __name__ == '__main__':
    if sys.argv[1] == 'audit':
        audit('integrity_before_resume', backup=True)
    elif sys.argv[1] == 'diagnose':
        diagnose()
    elif sys.argv[1] == 'resume':
        from wattbot.kohaku_live import prepare
        from wattbot.paperqa_agent import NativeTrace
        original_symbol = NativeTrace.symbol
        def fast_symbol(frame):
            if 'kohakurag' not in frame.f_code.co_filename:
                return None
            return original_symbol(frame)
        NativeTrace.symbol = staticmethod(fast_symbol)
        try:
            asyncio.run(prepare(ROOT, REFERENCE, INDEX))
        except Exception as exc:
            import traceback
            save(INDEX / 'resume_failure.json', {'error_type':type(exc).__name__,
                'error':str(exc), 'traceback':traceback.format_exc(), 'paid_calls':0})
            raise
    elif sys.argv[1] == 'verify':
        audit('integrity_after_resume')
        before = json.loads((INDEX / 'integrity_before_resume.json').read_text())
        after = json.loads((INDEX / 'integrity_after_resume.json').read_text())
        assert after['documents'] == 122 and not after['missing']
        for key in ('checkpoint_sha256', 'document_record_sha256'):
            assert all(after[key][d] == value for d,value in before[key].items()), key
        print('all_119_original_documents_unchanged', flush=True)
    elif sys.argv[1] == 'reload':
        asyncio.run(reload_query())
    elif sys.argv[1] == 'measure-context':
        from wattbot.kohaku_live import pipeline, answer
        from wattbot.backbone_live import inputs, verified_limits
        from wattbot.common import digest
        from wattbot.contracts import ContractError
        limits, _ = verified_limits(OUT)
        class ReplayOnly:
            def call(self, candidate, question_id, limits, kwargs, **unused):
                try:
                    body, _ = limits.request(kwargs)
                except ContractError:
                    raw = json.dumps(kwargs, ensure_ascii=False).encode()
                    save(INDEX / 'native_context_bound_diagnosis.json', {
                        'question_id':question_id, 'native_kwargs_utf8_bytes':len(raw),
                        'native_kwargs_sha256':hashlib.sha256(raw).hexdigest(),
                        'paid_calls':0, 'policy':'Exact paid planner response replay; real unchanged native retrieval; answer not dispatched'})
                    print('native_answer_request_kwargs_bytes', len(raw), flush=True)
                    raise
                directory = ROOT / 'outputs/research/backbone_api_budget'
                entries = json.loads((directory / 'global_budget.json').read_text())['entries']
                exact = [e for e in entries if e['candidate'] == candidate and e['question_id'] == question_id
                    and e['request_hash'] == digest(body) and e['status'] == 'completed']
                assert exact, 'Replay-only measurement forbids unpaid/generated responses'
                return json.loads((directory / f'response-{exact[-1]["number"]:04d}.json').read_text())
        module, engine = pipeline(ROOT, REFERENCE, INDEX, ReplayOnly(), limits, 'q562')
        try:
            asyncio.run(answer(module, engine, inputs(ROOT, OUT)[0]))
        except ContractError as exc:
            print(type(exc).__name__, str(exc), flush=True)
