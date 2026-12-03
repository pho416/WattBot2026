"""Authorize only the genuinely missing new rate-scope recovery proof."""
from pathlib import Path
import zipfile

from wattbot.api_budget import ModelLimit, SharedBudget
from wattbot.benchmark import load_inputs
from wattbot.common import file_hash
from wattbot.contracts import EvidencePacket, SourceSpan
from wattbot.scientific_run import read
from wattbot.source_selection import rate_requirements, source_prompt
from wattbot.storage import save
from wattbot.upstream_mechanisms import PINS

ROOT = Path(__file__).resolve().parents[4]
OUTPUT = Path(__file__).resolve().parent


def run():
    prior = OUTPUT / 'fresh_production'
    questions = load_inputs(ROOT, prior)
    scope = read(OUTPUT / 'native_scope_q133_hierarchy.json')
    assert any(item['selected_native_paragraphs'] for item in scope['trace']['source_hierarchy_recovery'])
    changed_ids = [question.id for question in questions if rate_requirements(question)]
    assert changed_ids == [scope['question']['id']]
    output = OUTPUT / 'scope_ablation'
    output.mkdir(exist_ok=False)
    for name in ['selection.json', 'inputs.json', 'input_receipt.json']:
        save(output / name, read(prior / name))
    policy = read(prior / 'experimental_policy.json')
    paths = list((ROOT / 'wattbot').glob('*.py')) + list((ROOT / 'tests').glob('*.py')) + list(OUTPUT.glob('*.py'))
    policy['source_hashes'] = {str(path): file_hash(path) for path in paths}
    policy['new_scope_mechanism_promoted'] = False
    policy_path = output / 'experimental_policy.json'
    save(policy_path, policy)
    frozen = read(prior / 'prediction_freeze.json')
    controls = {}
    for question in questions:
        path = prior / 'questions' / (question.id + '.json')
        assert file_hash(path) == frozen['predictions'][question.id]
        controls[question.id] = {'path': str(path), 'sha256': file_hash(path)}
    protocol = read(prior / 'protocol.json')
    protocol.update(controls=controls, charged_question_ids=changed_ids, policy=str(policy_path),
        native_tag='kohaku_scope_native_unused', scientific_tag='kohaku_rate_scope_recovery',
        maximum_physical_calls=1, maximum_physical_calls_per_question=1,
        measurement_kind='exposed_rate_scope_ablation_fixed_first_proof',
        preservation='First proof remains the exact saved response; not regenerated or represented as a new-prompt model prediction')
    limits = ModelLimit(**protocol['limits'])
    parsed = []
    for item in scope['packets']:
        fields = dict(item, spans=[SourceSpan(**span) for span in item['spans']])
        parsed.append(EvidencePacket(**fields))
    question = next(question for question in questions if question.id in changed_ids)
    size = len(source_prompt(ROOT, question, parsed).encode())
    assert size + 20000 <= limits.max_request_bytes
    protocol['recovery_prompt_preflight_bytes'] = size
    budget = SharedBudget.for_workspace(ROOT)
    protocol['budget_before'] = budget.receipt()
    save(output / 'protocol.json', protocol)
    auth = read(prior / 'live_authorization.json')
    paths += [Path(path) for path in auth['source_hashes'] if '/upstream/kohaku/' in path]
    paths += [policy_path, OUTPUT / 'native_scope_q133_hierarchy.json', OUTPUT / 'pytest_before_scope_paid.log',
              OUTPUT / 'provider_contract.json']
    paths += [output / name for name in ['selection.json', 'inputs.json', 'input_receipt.json']]
    for name, (_, relative, _, _) in PINS.items():
        paths += [ROOT.parent / 'research_upstream' / name / relative, ROOT.parent / 'research_upstream' / name / 'LICENSE']
    auth.update(protocol_sha256=file_hash(output / 'protocol.json'),
        permitted_candidates=[protocol['scientific_tag']], source_hashes={str(path): file_hash(path) for path in paths},
        latest_user_scope='Step 8 controlled condition-alignment/native passage recovery, one genuinely new proof only',
        runtime_amendment='Original first proof fixed; missing exact question rate triggers native hierarchy traversal in an already retrieved source document; no gold document hints, no index rebuild; source precision fix replayed offline')
    authorization = output / 'live_authorization.json'
    save(authorization, auth)
    with zipfile.ZipFile(output / 'source_snapshot.zip', 'x', zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(set(paths)):
            name = path.relative_to(ROOT) if path.is_relative_to(ROOT) else Path('research_upstream') / path.relative_to(ROOT.parent / 'research_upstream')
            archive.write(path, str(name))
    budget.authorize_fidelity(authorization, output / 'protocol.json')
    budget.authorize_single_writer(OUTPUT.parent / 'windows_single_writer_confirmation.json')
    print('READY: one new recovery proof only; source-native scoped passage verified offline;', size,
          'prompt bytes; remaining', budget.receipt()['remaining_working_dollars'])


if __name__ == '__main__':
    run()
