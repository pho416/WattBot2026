"""Read-only exposed-source probe and baseline preservation, never inference."""
import asyncio
import hashlib
import json
from pathlib import Path
import sqlite3
import time
from types import SimpleNamespace
import zipfile

from kohakuvault import DataPacker
from wattbot.contracts import Question
from wattbot.kohaku_recovery import recover_question_pages
from wattbot.scientific import native_packets
from wattbot.source_selection import source_prompt


ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
AUDIT = OUT.parent / 'post_submission_0843_audit'
CHANGED = {'wattbot/kohaku_recovery.py', 'wattbot/kohaku_production.py'}


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def hashed(path):
    checksum = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1048576), b''):
            checksum.update(block)
    return checksum.hexdigest()


class ReadOnlyNativeRecords:
    def __init__(self, path):
        self.connection = sqlite3.connect(f'file:{path}?mode=ro', uri=True)
        self.packer = DataPacker('msgpack')

    async def get_node(self, identifier):
        row = self.connection.execute('SELECT value FROM rag_nodes_kv WHERE key=?',
                                      (identifier.encode('utf-8'),)).fetchone()
        if not row or not row[0].startswith(bytes.fromhex('894b010400000000564b')):
            raise ValueError('Unrecognized native serialization; do not guess a decoder')
        record = self.packer.unpack(row[0], 10)
        return SimpleNamespace(node_id=record['node_id'], kind=SimpleNamespace(value=record['kind']),
            text=record['text'], child_ids=record['child_ids'], metadata=record['metadata'],
            parent_id=record.get('parent_id'))

    async def get_context(self, identifier, *, parent_depth, child_depth):
        assert parent_depth == 1 and child_depth == 0
        node = await self.get_node(identifier)
        context = [node]
        if node.parent_id:
            context.append(await self.get_node(node.parent_id))
        return context


def main():
    baseline = read(AUDIT / 'BASELINE_MANIFEST.json')
    protocol = read(ROOT / 'outputs/submission/trial_01/protocol.json')
    checks = {'submitted_csv': hashed(ROOT / 'submission.csv') == baseline['submission_sha256'],
        '317_checkpoints': all(hashed(ROOT / 'outputs/submission/trial_01/questions' / f'{identifier}.json') == sha
            for identifier, sha in baseline['checkpoint_hashes'].items()),
        'frozen_protocol': hashed(ROOT / 'outputs/submission/trial_01/protocol.json') == baseline['protocol_sha256']}
    preserved = {}
    with zipfile.ZipFile(AUDIT / 'baseline/prediction_source_receipts.zip') as archive:
        for name in archive.namelist():
            if name in CHANGED:
                continue
            checksum = hashlib.sha256()
            with archive.open(name) as stream:
                for block in iter(lambda: stream.read(1048576), b''):
                    checksum.update(block)
            preserved[name] = hashed(ROOT / name) == checksum.hexdigest()
    checks['archived_sources_checkpoints_ledgers_policy_unchanged_except_two_experimental_files'] = all(preserved.values())
    source_checks = {path: hashed(Path(path)) == sha
        for path, sha in baseline['source_index_dataset_hashes'].items()
        if Path(path) not in {ROOT / name for name in CHANGED}}
    checks['other_source_index_dataset_hashes'] = all(source_checks.values())
    assert all(checks.values()), {name: value for name, value in preserved.items() if not value}
    documents = {item['doc_id']: item for item in read(ROOT / 'data/processed/parse_manifest.json')['documents']
                 if item['status'] == 'ok'}
    corpus = SimpleNamespace(documents=documents)
    database = Path(protocol['index']) / 'native.db'
    before = hashed(database)
    store = ReadOnlyNativeRecords(database)
    observations = []
    paths = {'q243': 'production_serialized_development', 'q222': 'production_development',
             'q133': 'source_native_integration/scope_ablation'}
    targets = {'q243': ('dodge2022', '6.1'), 'q222': ('gao2025', '1,247.61'),
               'q133': ('griggs2024', '1-2 req/s')}
    for identifier, relative in paths.items():
        folder = ROOT / 'outputs/research/linux_migration_20261115' / relative
        inputs = read(folder / 'inputs.json')
        question = Question.from_dict(next(item for item in inputs if item['id'] == identifier))
        record = read(folder / 'questions' / f'{identifier}.json')
        if 'native_evidence' in record:
            packets = native_packets({'evidence': record['native_evidence']}, corpus)
            trajectory_kind = 'preserved_native_contexts'
        else:
            evidence = [{'doc_id': item['doc_id'], 'node_id': item['chunk_id'], 'text': item['text'],
                'page': item['page'], 'metadata': {'source_sha256': item['source_sha256']}}
                for item in record['evidence'] if item['source_kind'] == 'native_kohaku_context']
            packets = native_packets({'evidence': evidence}, corpus)
            trajectory_kind = 'preserved_proof_contexts_may_include_prior_recovery'
        raw = record['proof_attempts'][0]['raw_proof']
        start = time.perf_counter()
        recovered, trace = asyncio.run(recover_question_pages(SimpleNamespace(store=store), question,
            corpus, raw, packets, prompt_builder=lambda question, packets: source_prompt(ROOT, question, packets)))
        doc_id, text_marker = targets[identifier]
        observations.append({'id': identifier, 'diagnostic_only_not_independent_validation': True,
            'trajectory_kind': trajectory_kind, 'initial_packet_count': len(packets),
            'eligible_target_document': doc_id in trace['eligible_documents'],
            'target_marker_present_before': any(packet.doc_id == doc_id and text_marker in packet.text for packet in packets),
            'target_marker_in_new_packets': any(packet.doc_id == doc_id and text_marker in packet.text for packet in recovered),
            'initial_prompt_bytes': len(source_prompt(ROOT, question, packets).encode('utf-8')),
            'final_prompt_bytes': len(source_prompt(ROOT, question, packets + recovered).encode('utf-8')),
            'elapsed_seconds': time.perf_counter() - start,
            'trace': trace,
            'new_original_packets': [{'id': packet.id, 'doc_id': packet.doc_id, 'page': packet.page,
                'text': packet.text, 'source_sha256': packet.source_sha256} for packet in recovered]})
    store.connection.close()
    checks['native_db_unchanged_after_probe'] = before == hashed(database)
    result = {'checks': checks, 'preserved_archive_file_count': len(preserved),
        'changed_experimental_sources': {path: hashed(ROOT / path) for path in sorted(CHANGED)},
        'new_paid_calls': 0, 'new_clones': 0, 'protected_answer_files_opened': 0,
        'native_db_sha256': before,
        'probe_contract': 'SQLite mode=ro; installed DataPacker, native node/parent fields only. Not vector retrieval, LLM generation, or an accuracy ablation.',
        'runtime_uses_no_target_ids_or_markers': True, 'observations': observations}
    with (OUT / 'OFFLINE_RESULTS.json').open('x', encoding='utf-8') as stream:
        json.dump(result, stream, ensure_ascii=False, indent=2)
    print(json.dumps({'checks': checks, 'diagnostics': [{key: value for key, value in item.items()
        if key not in {'trace', 'new_original_packets'}} for item in observations]}, indent=2))


if __name__ == '__main__':
    main()
