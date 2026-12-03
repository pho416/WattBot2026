"""Freeze a new changed-head ablation; preserve all historical predictions."""
from pathlib import Path
import zipfile

from wattbot.api_budget import ModelLimit, SharedBudget
from wattbot.benchmark import load_inputs
from wattbot.common import file_hash
from wattbot.evidence_selection import operand_inventory, selection_prompt
from wattbot.corpus import Corpus
from wattbot.kohaku_production import selected_head
from wattbot.scientific import native_packets
from wattbot.scientific_run import read
from wattbot.storage import save
from wattbot.upstream_mechanisms import PINS

ROOT = Path(__file__).resolve().parents[4]
OUTPUT = Path(__file__).resolve().parent


def run():
    prior = OUTPUT.parent / 'production_serialized_development'
    questions = load_inputs(ROOT, prior)
    frozen = read(prior / 'prediction_freeze.json')
    output = OUTPUT / 'selection_ablation'
    output.mkdir(exist_ok=False)
    for name in ['selection.json', 'inputs.json', 'input_receipt.json']:
        save(output / name, read(prior / name))
    policy = read(OUTPUT.parent / 'production_selection_serialized.json')
    paths = list((ROOT / 'wattbot').glob('*.py')) + list((ROOT / 'tests').glob('*.py'))
    paths += list(OUTPUT.glob('*.py'))
    paths += [ROOT / 'README.md', ROOT / 'THIRD_PARTY_NOTICES.md', OUTPUT / 'upstream_pins.json',
              OUTPUT / 'provider_contract.json', OUTPUT / 'serialization_whitespace_replay.json',
              OUTPUT / 'native_recovery_offline.json', OUTPUT / 'pytest_final_before_paid.log']
    for name, (_, relative, _, _) in PINS.items():
        paths += [ROOT.parent / 'research_upstream' / name / relative,
                  ROOT.parent / 'research_upstream' / name / 'LICENSE']
    policy.update(evidence_complete_selection=True, controlled_experiment=True,
        source_hashes={str(path): file_hash(path) for path in paths if path.suffix == '.py'},
        new_mechanism_promoted=False, baseline_retention_only=True,
        experiment='Explicit requirement/operand/span/scope proof plus bounded native recovery; not a trained TAGOP or FinQA reproduction')
    policy_path = output / 'experimental_policy.json'
    save(policy_path, policy)
    assert selected_head(policy_path) == 'source_bound_scientific'
    protocol = read(prior / 'protocol.json')
    limits = ModelLimit(**protocol['limits'])
    controls = {}
    corpus = Corpus.load(ROOT)
    prompt_sizes = {}
    for question in questions:
        path = prior / 'questions' / (question.id + '.json')
        assert file_hash(path) == frozen['predictions'][question.id]
        controls[question.id] = {'path': str(path), 'sha256': file_hash(path)}
        original = read(path)
        packets = native_packets(dict(original, evidence=original['native_evidence']), corpus)
        inventory = operand_inventory(ROOT, packets)
        assert all(not item['selection_and_units_verified'] for item in inventory)
        prompt_sizes[question.id] = len(selection_prompt(ROOT, question, packets).encode())
        assert prompt_sizes[question.id] + 20000 <= limits.max_request_bytes
    budget = SharedBudget.for_workspace(ROOT)
    protocol.update(policy=str(policy_path), controls=controls, native_tag='kohaku_evidence_selection_native_unused',
        scientific_tag='kohaku_evidence_selection_scientific', maximum_physical_calls=2*len(questions),
        maximum_physical_calls_per_question=2, native_baseline_calls=0, targeted_recovery=True,
        table_adapter='diagnosed_original_bound_pages_only_max_2_cached',
        measurement_kind='changed_head_on_exposed_frozen_native_evidence', budget_before=budget.receipt(),
        prompt_bytes=prompt_sizes, retention_rule='Strict paired answer-correctness gain without correctness regressions; otherwise leave feature off')
    save(output / 'protocol.json', protocol)
    auth = read(prior / 'live_authorization.json')
    paths += [output / name for name in ['selection.json', 'inputs.json', 'input_receipt.json', 'experimental_policy.json']]
    retained = [Path(path) for path in auth['source_hashes'] if '/upstream/kohaku/' in path]
    paths += retained
    auth.update(protocol_sha256=file_hash(output / 'protocol.json'), permitted_candidates=[protocol['scientific_tag']],
        source_hashes={str(path): file_hash(path) for path in paths},
        latest_user_scope='Source-native Step 8 integration; paid controlled changed-head comparison on exposed permitted questions, no repeated native baseline calls',
        runtime_amendment='Offline evidence/span/unit/recovery checks passed; explicit trained-model deviations; canonical global budget and original model/pricing retained',
        provider_receipt=str(OUTPUT / 'provider_contract.json'), provider_receipt_sha256=file_hash(OUTPUT / 'provider_contract.json'))
    authorization = output / 'live_authorization.json'
    save(authorization, auth)
    with zipfile.ZipFile(output / 'source_snapshot.zip', 'x', zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(set(paths)):
            name = path.relative_to(ROOT) if path.is_relative_to(ROOT) else Path('research_upstream') / path.relative_to(ROOT.parent / 'research_upstream')
            archive.write(path, str(name))
    budget.authorize_fidelity(authorization, output / 'protocol.json')
    budget.authorize_single_writer(OUTPUT.parent / 'windows_single_writer_confirmation.json')
    print('READY', len(questions), 'frozen questions;', prompt_sizes, '; allowance', budget.receipt()['remaining_working_dollars'])


if __name__ == '__main__':
    run()
