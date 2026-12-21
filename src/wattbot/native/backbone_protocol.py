"""Freeze a three-way, question-only development protocol before predictions."""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess

from wattbot.native.benchmark import eligible, selected_inputs
from wattbot.common import digest, file_hash
from wattbot.contracts import ContractError
from wattbot.native.paperqa_sources import UPSTREAM_COMMIT
from wattbot.storage import save

KOHAKU_COMMIT = 'f3d27c8d24616b75508795766355632640979e5b'
SCORER_SHA = '73f3099ae1e680f71abddc5be8a6fd462c693ad021289acf3022f261c7edd5c4'
SEED = 'wattbot-faithful-backbone-duel-2026-11-14'


def reference_pin(reference: Path, expected: str):
    sha = subprocess.run(['git', '-c', f'safe.directory={reference.as_posix()}',
                          '-C', str(reference), 'rev-parse', 'HEAD'],
                         capture_output=True, text=True, check=True).stdout.strip()
    if sha != expected:
        raise ContractError(f'Upstream reference pin mismatch: {reference.name}')
    return sha


def freeze(root: Path, output: Path, reference_root: Path, snapshot_receipt: Path, size=8):
    if file_hash(root / 'Score.py') != SCORER_SHA:
        raise ContractError('Official scorer changed')
    snapshot = json.loads(snapshot_receipt.read_text(encoding='utf-8'))
    archive = snapshot_receipt.with_suffix('.zip')
    if file_hash(archive) != snapshot['zip_sha256']:
        raise ContractError('Recoverable source snapshot hash mismatch')
    pins = {'paperqa': reference_pin(reference_root / 'paper-qa', UPSTREAM_COMMIT),
            'kohaku': reference_pin(reference_root / 'KohakuRAG', KOHAKU_COMMIT)}
    allowed, development, blocked = eligible(root)
    exposed = set()
    # Read filenames/IDs only, never historical answers as new retrieval hints.
    for directory in (root / 'outputs').rglob('questions'):
        exposed.update(p.stem for p in directory.glob('*.json'))
    for selection in (root / 'outputs/core_v2').rglob('selection.json'):
        exposed.update(json.loads(selection.read_text(encoding='utf-8')).get('question_ids', []))
    fresh = allowed - exposed
    if type(size) is not int or not 1 <= size <= len(fresh):
        raise ContractError('Insufficient permitted development questions')
    ids = sorted(fresh, key=lambda q: hashlib.sha256((SEED + ':' + q).encode()).hexdigest())[:size]
    output.mkdir(parents=True, exist_ok=False)
    protocol = {'schema': 1, 'created_at': datetime.now(timezone.utc).isoformat(),
        'seed': SEED, 'question_ids': ids, 'size': size,
        'candidates': ['repaired_wattbot', 'kohaku_source_native', 'paperqa_source_native'],
        'selection': 'SHA256(seed:ID), no labels; exclude documented protected and historical prediction IDs',
        'eligible_count': len(fresh), 'development_count': len(development),
        'blocked_count': len(blocked), 'excluded_exposed_count': len(allowed & exposed),
        'exposure_limit': 'Undocumented historical exposure is not certified.',
        'reference_pins': pins, 'scorer_sha256': SCORER_SHA,
        'split_sha256': file_hash(root / 'data/splits/retrieval_seed2026.json'),
        'lock_sha256': file_hash(root / 'outputs/research/LOCKED_DEV_EVAL_MANIFEST.json'),
        'source_snapshot': str(archive), 'source_snapshot_sha256': snapshot['zip_sha256'],
        'source_snapshot_receipt_sha256': file_hash(snapshot_receipt),
        'metrics': ['official_score', 'answer_correctness', 'document_citation_f1',
            'false_abstentions', 'incorrect_answers', 'supporting_passage_coverage',
            'all_operand_coverage', 'numeric_unit_errors', 'cost', 'latency', 'api_calls'],
        'scoring': 'Unmodified Score.py; official score differs from answer correctness; row ref Jaccard is not F1',
        'budget': {'hard_cap_dollars': '2.00', 'working_cap_dollars': '1.80',
            'safety_reserve_dollars': '0.20', 'shared_across_all_candidates': True,
            'max_generation_calls': 256, 'reserve_before_every_http_attempt': True},
        'paid_policy': 'No paid inference before Gates 1-4 pass for both candidates',
        'sample_reduction': 'Before any paid prediction, use the same predetermined prefix of IDs for all three; never replace IDs after outcomes',
        'errors': 'Operational failures remain failures; no conversion to NA or denominator removal; incomplete comparison has no winner',
        'model_policy': 'Same explicit answer model where supported; disclose planner/summary/embedding differences and bound every call',
        'evidence_policy': 'Full 122-PDF corpus; no gold retrieval hints; freeze original page/span/operand/coordinate evidence before separate evaluation',
        'protected_policy': 'Do not read locked development or frozen validation questions/answers',
        'selection_policy': 'No replacement of the control without completed paired score improvement and explained regressions',
        'restrictions': ['no Score.py edits', 'no commit', 'no push', 'no historical artifact overwrite']}
    protocol['protocol_digest'] = digest(protocol)
    save(output / 'protocol.json', protocol)  # immutable identity BEFORE question text
    inputs = selected_inputs(root, ids)
    save(output / 'inputs.json', inputs)
    save(output / 'input_receipt.json', {'inputs_digest': digest(inputs),
        'inputs_sha256': file_hash(output / 'inputs.json'),
        'protocol_sha256': file_hash(output / 'protocol.json')})
    return {'protocol': str(output / 'protocol.json'), 'size': size, 'question_ids': ids}
