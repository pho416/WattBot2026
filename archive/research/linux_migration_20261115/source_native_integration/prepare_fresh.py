"""Disjoint question-only development freeze for real production validation."""
from decimal import Decimal
import hashlib
from pathlib import Path
import zipfile

from wattbot.api_budget import SharedBudget
from wattbot.benchmark import eligible, selected_inputs
from wattbot.common import digest, file_hash
from wattbot.scientific_run import read
from wattbot.storage import save
from wattbot.upstream_mechanisms import PINS

ROOT = Path(__file__).resolve().parents[4]
OUTPUT = Path(__file__).resolve().parent


def run():
    replay = read(OUTPUT / 'span_replay_evaluation.json')
    assert replay['retention_correctness_gate'] and not replay['correctness_regressions']
    failed = read(OUTPUT / 'selection_ablation/evaluation.json')
    assert not failed['retention_correctness_gate']
    budget = SharedBudget.for_workspace(ROOT)
    allowed, _, _ = eligible(ROOT)
    exposed = set()
    for path in (ROOT / 'outputs').rglob('inputs.json'):
        rows = read(path)
        if isinstance(rows, list):
            exposed.update(row['id'] for row in rows if isinstance(row, dict) and 'id' in row)
    exposed.update(entry['question_id'] for entry in budget._read()['entries'])
    seed = 'wattbot-source-native-production-linux-20261115'
    ids = sorted(allowed - exposed, key=lambda identifier: hashlib.sha256((seed + ':' + identifier).encode()).hexdigest())[:8]
    assert len(ids) == 8
    output = OUTPUT / 'fresh_production'
    output.mkdir(exist_ok=False)
    selection = {'schema': 1, 'seed': seed, 'question_ids': ids, 'size': len(ids),
        'selection': 'Eligible development SHA256(seed:ID), excludes every saved inputs/journal ID before reading text; no gold or reference hints',
        'split_sha256': file_hash(ROOT / 'data/splits/retrieval_seed2026.json'),
        'lock_sha256': file_hash(ROOT / 'outputs/research/LOCKED_DEV_EVAL_MANIFEST.json'),
        'locked_and_frozen_questions_excluded': True,
        'freshness_limit': 'Undocumented historical exposure cannot be certified'}
    save(output / 'selection.json', selection)
    rows = selected_inputs(ROOT, ids)
    save(output / 'inputs.json', rows)
    save(output / 'input_receipt.json', {'selection_sha256': file_hash(output / 'selection.json'),
        'inputs_sha256': file_hash(output / 'inputs.json'), 'inputs_digest': digest(rows)})
    prior = OUTPUT.parent / 'production_serialized_development'
    policy = read(OUTPUT.parent / 'production_selection_serialized.json')
    paths = list((ROOT / 'wattbot').glob('*.py')) + list((ROOT / 'tests').glob('*.py')) + list(OUTPUT.glob('*.py'))
    policy.update(evidence_complete_selection=False, source_span_selection=True, controlled_experiment=True,
        source_span_evaluation_path=str(OUTPUT / 'span_replay_evaluation.json'),
        source_span_evaluation_sha256=file_hash(OUTPUT / 'span_replay_evaluation.json'),
        source_hashes={str(path): file_hash(path) for path in paths},
        source_span_review='Unique verbatim whitespace-only source quote selects original span; explicit Boolean copied lines preserve verdict, not new semantic judgment',
        failed_explicit_requirements_evaluation=str(OUTPUT / 'selection_ablation/evaluation.json'))
    policy_path = output / 'experimental_policy.json'
    save(policy_path, policy)
    protocol = read(prior / 'protocol.json')
    protocol.update(question_ids=ids, policy=str(policy_path), native_tag='kohaku_source_span_fresh_native',
        scientific_tag='kohaku_source_span_fresh_scientific', measurement_kind='fresh_development',
        budget_before=budget.receipt(), targeted_recovery=True,
        table_adapter='diagnosed_original_bound_pages_only_max_2_cached',
        native_semantics='Original native planner/retrieval/frequency/expansion/synthesis; optional proof-planned recovery reuses the same pipeline; source-native span adapter after retrieval',
        comparative_scope='Fresh native versus source-bound production; raw-response parser control is paired post-processing, not a separately generated historical-head baseline')
    assert Decimal(protocol['worst_full_quota_dollars']) <= Decimal(budget.receipt()['remaining_working_dollars'])
    save(output / 'protocol.json', protocol)
    auth = read(prior / 'live_authorization.json')
    paths += [Path(path) for path in auth['source_hashes'] if '/upstream/kohaku/' in path]
    paths += [policy_path, output / 'selection.json', output / 'inputs.json', output / 'input_receipt.json',
        OUTPUT / 'provider_contract.json', OUTPUT / 'span_replay_evaluation.json', OUTPUT / 'serialization_whitespace_replay.json',
        OUTPUT / 'pytest_before_fresh.log', ROOT / 'THIRD_PARTY_NOTICES.md']
    for name, (_, relative, _, _) in PINS.items():
        paths += [ROOT.parent / 'research_upstream' / name / relative, ROOT.parent / 'research_upstream' / name / 'LICENSE']
    auth.update(protocol_sha256=file_hash(output / 'protocol.json'),
        permitted_candidates=[protocol['native_tag'], protocol['scientific_tag']],
        source_hashes={str(path): file_hash(path) for path in paths},
        latest_user_scope='Step 8 source-native integration and permitted disjoint production evaluation within the existing global $2 authorization',
        runtime_amendment='Reject regressing duplicate evidence-schema head; test lossless native source-span selection and bounded recovery; exact pinned source helpers and unchanged scorer',
        provider_receipt=str(OUTPUT / 'provider_contract.json'), provider_receipt_sha256=file_hash(OUTPUT / 'provider_contract.json'))
    authorization = output / 'live_authorization.json'
    save(authorization, auth)
    with zipfile.ZipFile(output / 'source_snapshot.zip', 'x', zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(set(paths)):
            name = path.relative_to(ROOT) if path.is_relative_to(ROOT) else Path('research_upstream') / path.relative_to(ROOT.parent / 'research_upstream')
            archive.write(path, str(name))
    budget.authorize_fidelity(authorization, output / 'protocol.json')
    budget.authorize_single_writer(OUTPUT.parent / 'windows_single_writer_confirmation.json')
    print('READY: 8 disjoint frozen question-only inputs; max 32 physical calls;',
          protocol['worst_full_quota_dollars'], 'full quota bound; remaining', budget.receipt()['remaining_working_dollars'])


if __name__ == '__main__':
    run()
