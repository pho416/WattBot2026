from collections import Counter
from dataclasses import asdict
import hashlib
import json
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

import numpy as np
from kohakuvault import KVault, VectorKVault
from wattbot.common import file_hash
from wattbot.contracts import ContractError, EvidenceError, Question
from wattbot.corpus import Corpus
from wattbot.scientific import evaluate_proof, native_packets

OUTPUT = Path(__file__).resolve().parent
DUEL = ROOT / 'outputs/research/backbone_duel_20261114'


def save(name, value):
    with (OUTPUT / name).open('x', encoding='utf-8') as stream:
        json.dump(value, stream, indent=2)
        stream.write('\n')


def verify():
    started = time.perf_counter()
    corpus = Corpus.load(ROOT)
    index = DUEL / 'kohaku_index'
    historical = json.loads((index / 'integrity_after_resume.json').read_text())
    counts = Counter()
    links = {}
    digesters = {}
    fragments = 0
    with KVault(index / 'native.db', table='rag_nodes_kv', read_only=True) as vault, VectorKVault(
            str(index / 'native.db'), table='rag_nodes_vec', dimensions=1024,
            metric='cosine', read_only=True) as vectors:
        vault.enable_auto_pack()
        vectors.enable_auto_pack()
        keys = sorted(key.decode() if isinstance(key, bytes) else key for key in vault.keys())
        keys.remove('__kohakurag_meta__')
        keyset = set(keys)
        for position, key in enumerate(keys):
            record = vault[key]
            doc_id = record['metadata']['document_id']
            expected_hash = corpus.documents[doc_id]['source_sha256']
            assert record['metadata'].get('source_sha256', vault[doc_id]['metadata']['source_sha256']) == expected_hash
            embedding, vector_id = vectors.get_by_id(record['vector_row_id'])
            embedding = np.asarray(embedding, dtype=np.float32)
            assert embedding.shape == (1024,) and np.isfinite(embedding).all()
            assert vector_id == key
            assert record['node_id'] == key
            assert record['parent_id'] is None or record['parent_id'] in keyset
            assert set(record['child_ids']) <= keyset
            links[key] = (record['parent_id'], record['child_ids'])
            counts[doc_id] += 1
            digesters.setdefault(doc_id, hashlib.sha256()).update(json.dumps(record, sort_keys=True).encode())
            digesters[doc_id].update(embedding.tobytes())
            if record['metadata'].get('source_fragment'):
                parent = vault[record['parent_id']]['text']
                start = record['metadata']['paragraph_char_start']
                end = record['metadata']['paragraph_char_end']
                assert record['text'] == parent[start:end]
                fragments += 1
            if position % 20000 == 0:
                print(f'Authenticated native nodes: {position}/{len(keys)}', flush=True)
        for key, (parent, children) in links.items():
            assert parent is None or key in links[parent][1]
            assert all(links[child][0] == key for child in children)
        digests = {doc_id: digest.hexdigest() for doc_id, digest in digesters.items()}
        assert digests == historical['document_record_sha256']
        checkpoints = {path.stem: json.loads(path.read_text()) for path in (index / 'documents').glob('*.json')}
        assert set(counts) == set(checkpoints) == set(corpus.documents)
        assert all(counts[doc_id] == checkpoint['nodes'] for doc_id, checkpoint in checkpoints.items())
        assert vectors.info()['count'] == len(keys) == 91339
        save('kohaku_native_integrity.json', {'status': 'passed', 'documents': len(counts),
            'nodes': len(keys), 'vectors': vectors.info()['count'], 'dimension': 1024,
            'all_document_node_and_vector_hashes_match_pre_migration_audit': True,
            'all_reciprocal_parent_child_links_valid': True, 'all_vectors_finite': True,
            'exact_source_fragments_checked': fragments, 'read_only_native_bindings': True,
            'new_embeddings_generated': False, 'paid_api_calls': 0, 'indexes_rebuilt': 0,
            'seconds': time.perf_counter() - started, 'document_record_sha256': digests})
        questions, native = {}, {}
        for folder in (DUEL, DUEL / 'confirmation'):
            freeze = json.loads((folder / 'prediction_freeze.json').read_text())
            frozen = {path.replace('\\', '/'): value for path, value in freeze['predictions']['kohaku_source_native'].items()}
            receipt = json.loads((folder / 'input_receipt.json').read_text())
            assert file_hash(folder / 'inputs.json') == receipt['inputs_sha256']
            for raw in json.loads((folder / 'inputs.json').read_text()):
                question = Question.from_dict(raw)
                assert question.id not in questions
                questions[question.id] = question
                path = folder / 'live/kohaku_source_native/questions' / (question.id + '.json')
                assert file_hash(path) == frozen[path.relative_to(folder).as_posix()]
                record = json.loads(path.read_text())
                for evidence in record['evidence']:
                    source = vault[evidence['node_id']]
                    assert evidence['text'] == source['text'] and evidence['metadata'] == source['metadata']
                native[question.id] = record
        source = DUEL / 'answer_head'
        head_freeze = json.loads((source / 'prediction_freeze.json').read_text())
        replay = source / 'adapter_replay'
        replay_freeze = json.loads((replay / 'prediction_freeze.json').read_text())
        records = []
        for question_id, question in questions.items():
            path = source / 'questions' / (question_id + '.json')
            assert file_hash(path) == head_freeze['predictions'][question_id]
            original = json.loads(path.read_text())
            packets = native_packets(native[question_id], corpus)
            proof = None
            failures = []
            for attempt in original['proof_attempts']:
                try:
                    proof = evaluate_proof(attempt['raw_proof'], question, packets)
                except (ContractError, EvidenceError, KeyError, ValueError, TypeError, AttributeError) as error:
                    failures.append(str(error))
                    continue
                if proof is not None:
                    break
            submission = native[question_id]['submission'] if proof is None else proof['submission']
            expected_path = replay / 'questions' / (question_id + '.json')
            assert file_hash(expected_path) == replay_freeze['predictions'][question_id]
            expected = json.loads(expected_path.read_text())
            assert submission == expected['submission']
            records.append({'id': question_id, 'checked_proof': proof is not None,
                'submission': submission, 'matches_prior_corrected_replay': True,
                'proof_errors': failures, 'saved_response_sha256': file_hash(path)})
        save('scientific_saved_response_replay.json', {'status': 'passed', 'questions': len(records),
            'all_outputs_match_prior_corrected_replay': True,
            'verified_proofs': sum(record['checked_proof'] for record in records),
            'mode': 'Offline replay of authenticated, previously paid responses',
            'gold_answers_read': False, 'independent_validation': False,
            'new_end_to_end_inference': False, 'paid_api_calls': 0, 'records': records})
        print(json.dumps({'native_integrity': 'passed', 'documents': len(counts), 'nodes': len(keys),
                          'replayed_questions': len(records), 'all_replay_outputs_identical': True}), flush=True)


if __name__ == '__main__':
    verify()
