"""One-shot receipt for the preserved table-off answer-head protocol; no inference."""
import ast
from dataclasses import asdict
from datetime import datetime, timezone
from decimal import Decimal
import json
from pathlib import Path
import shutil
import zipfile

from wattbot.api_budget import ModelLimit, SharedBudget
from wattbot.common import digest, file_hash
from wattbot.corpus import Corpus
from wattbot.scientific_run import controls, frozen_system, read
from wattbot.storage import save
import wattbot.scientific as scientific


def main():
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--full-prompt-continuation', action='store_true')
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[3]
    migration = Path(__file__).resolve().parent
    protocol_dir = root / 'outputs/research/backbone_duel_20261114/answer_contract'
    output = protocol_dir / 'linux_live'
    if args.full_prompt_continuation:
        original_protocol_dir = protocol_dir
        protocol_dir = original_protocol_dir / 'linux_full_prompt'
        protocol_dir.mkdir(exist_ok=True)
        protocol = read(original_protocol_dir / 'protocol.json')
        protocol['candidates'] = ['saved_native_control', 'kohaku_scientific_contract_full_prompt']
        protocol['continuation_of_prepared_protocol_sha256'] = file_hash(original_protocol_dir / 'protocol.json')
        protocol['operational_correction'] = 'Previous Linux run omitted literal SYSTEM += schema examples due to an AST reader defect. Its partial predictions/cost are preserved and excluded. This run restores the entire original prompt with the same 26 inputs, native controls, proof settings and price limits.'
        if (protocol_dir / 'protocol.json').exists():
            assert read(protocol_dir / 'protocol.json') == protocol
        else:
            save(protocol_dir / 'protocol.json', protocol)
        for name in ('inputs.json', 'source_snapshot.zip'):
            if (protocol_dir / name).exists():
                assert file_hash(protocol_dir / name) == file_hash(original_protocol_dir / name)
            else:
                shutil.copyfile(original_protocol_dir / name, protocol_dir / name)
        output = protocol_dir
    output.mkdir(exist_ok=True)
    authorization = output / 'live_authorization.json'
    if authorization.exists():
        raise RuntimeError('Preserve the existing authorization; never overwrite')
    protocol, questions, records, paths = controls(root, protocol_dir)
    corpus = Corpus.load(root)
    from kohakuvault import KVault
    vault_path = root / 'outputs/research/backbone_duel_20261114/kohaku_index/native.db'
    assert vault_path.is_file()
    vault = KVault(str(vault_path), table='rag_nodes_kv')
    checked = 0
    for record in records.values():
        for evidence in record['evidence']:
            original = vault[evidence['node_id']]
            assert evidence['text'] == original['text'] and evidence['metadata'] == original['metadata']
            checked += 1
    with zipfile.ZipFile(protocol_dir / 'source_snapshot.zip') as archive:
        tree = ast.parse(archive.read('wattbot/scientific.py').decode())
    historical = dict(vars(scientific))
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name in {'native_packets', 'proof_prompt', 'source_lines'}:
            exec(compile(ast.Module(body=[node], type_ignores=[]), '<preserved scientific source>', 'exec'), historical)
    assert frozen_system(protocol_dir) == scientific.SYSTEM
    limits = ModelLimit(**protocol['limits'])
    prompts = {}
    for question in questions:
        packets = scientific.native_packets(records[question.id], corpus)
        assert [asdict(packet) for packet in packets] == [asdict(packet) for packet in historical['native_packets'](records[question.id], corpus)]
        prompt = scientific.proof_prompt(question, packets)
        assert prompt == historical['proof_prompt'](question, packets)
        body, reserve = limits.request({'model': limits.model, 'messages': [
            {'role': 'system', 'content': frozen_system(protocol_dir)}, {'role': 'user', 'content': prompt}],
            'temperature': 0, 'max_tokens': 8192, 'response_format': {'type': 'json_object'},
            'provider': {'max_price': {'request': '0'}}})
        prompts[question.id] = {'request_hash': digest(body), 'reservation_dollars': str(reserve)}
    endpoints_path = migration / 'evaluation_provider_endpoints.json'
    schema_path = migration / 'evaluation_provider_openapi.json'
    schema = read(schema_path)['components']['schemas']['ProviderPreferences']['properties']['max_price']['properties']['request']
    assert schema['type'] == 'string' and schema['description'] == 'Maximum price in USD per request'
    endpoints = []
    for endpoint in read(endpoints_path)['data']['endpoints']:
        pricing = endpoint['pricing']
        if (Decimal(pricing['prompt']) * 1000000 > Decimal(limits.input_per_million) or
                Decimal(pricing['completion']) * 1000000 > Decimal(limits.output_per_million)):
            continue
        assert endpoint['model_id'] == limits.model
        assert endpoint['context_length'] >= limits.context_tokens
        assert endpoint['max_completion_tokens'] >= limits.max_output_tokens
        assert {'temperature', 'max_tokens', 'response_format', 'reasoning'} <= set(endpoint['supported_parameters'])
        for key, price in pricing.items():
            if key not in {'prompt', 'completion', 'input_cache_read', 'input_cache_write', 'discount'}:
                assert Decimal(str(price)) == 0
            if key.startswith('input_cache'):
                assert Decimal(price) <= Decimal(limits.input_per_million) / 1000000
        assert endpoint['status'] == 0
        endpoints.append({key: endpoint.get(key) for key in (
            'provider_name', 'tag', 'pricing', 'quantization', 'context_length', 'max_completion_tokens')})
    assert endpoints
    provider_path = output / 'provider_contract.json'
    save(provider_path, {'verified': True, 'checked_at': datetime.now(timezone.utc).isoformat(),
        'limits': protocol['limits'], 'zero_request_fee_cap': '0', 'eligible_endpoints': endpoints,
        'endpoint_receipt_sha256': file_hash(endpoints_path), 'schema_sha256': file_hash(schema_path),
        'schema_pointer': '/components/schemas/ProviderPreferences/properties/max_price/properties/request',
        'policy': 'Original prompt/completion ceilings, no fallbacks, require parameters; opt-in zero per-request fee. No unverified fee assumption.',
        'variability': 'Quantization unknown or mxfp4. Record actual provider; changed serving provider confounds historical architecture-only attribution.'})
    tests = migration / 'pytest_live_runner_complete_prompt.log'
    assert '90 passed' in tests.read_text() and 'failed' not in tests.read_text()
    ownership = migration / 'windows_single_writer_confirmation.json'
    budget = SharedBudget.for_workspace(root)
    budget.authorize_single_writer(ownership)
    before = budget.receipt()
    assert not [entry for entry in budget._read()['entries'] if entry['candidate'] == protocol['candidates'][1]]
    assert Decimal(protocol['worst_full_quota_dollars']) < Decimal(before['remaining_working_dollars'])
    source_paths = list((root / 'wattbot').glob('*.py')) + list((root / 'tests').glob('*.py'))
    source_paths += [Path(__file__).resolve(), provider_path, endpoints_path, schema_path,
                     migration / 'evaluation_provider_routing.md', tests, ownership,
                     protocol_dir / 'inputs.json', protocol_dir / 'source_snapshot.zip',
                     root / 'data/splits/retrieval_seed2026.json',
                     root / 'outputs/research/LOCKED_DEV_EVAL_MANIFEST.json', root / 'Score.py']
    source_paths += list(paths.values())
    sources = {str(path): file_hash(path) for path in source_paths}
    save(authorization, {'policy': 'current-backbone-comparison', 'comparison_ready': True,
        'adapter_checks_passed': True, 'blocking_issues': [],
        'authorization': 'User instruction 2026-11-14: compare current candidates with disclosed figure/equation limitations',
        'latest_user_scope': 'Continue Steps 6-8 on Linux; Windows single-writer explicitly confirmed by USER. Finish measured compatible architecture.',
        'permitted_candidates': [protocol['candidates'][1]], 'source_hashes': sources,
        'protocol_sha256': file_hash(protocol_dir / 'protocol.json'),
        'provider_receipt': str(provider_path), 'provider_receipt_sha256': file_hash(provider_path),
        'native_snippets_verified_against_vault': checked, 'original_first_prompts_unchanged': len(prompts),
        'first_requests': prompts, 'budget_before': before,
        'fidelity_limitations': ['No chart pixel numerical reading', 'No full mathematical structure extraction',
            'Model-assessed semantic operand/header/scope entailment is not formal verification'],
        'source_changes': 'Migration paths, single-writer and opt-in transport fee guards; current scoped proof validation and table binding fixes. Table adapters disabled. Complete original SYSTEM includes both literal assignment and appended schema examples, exactly matching current SYSTEM. Prior base-only Linux predictions are excluded rather than mixed.',
        'tests': '90 focused synthetic tests passed; not an accuracy measurement'})
    with zipfile.ZipFile(output / 'linux_source_snapshot.zip', 'x', zipfile.ZIP_DEFLATED) as archive:
        for path in source_paths:
            archive.write(path, path.relative_to(root))
    budget.authorize_fidelity(authorization, protocol_dir / 'protocol.json')
    print(json.dumps({'ready': True, 'controls': len(questions), 'snippets': checked,
                      'budget': before}, indent=2))


if __name__ == '__main__':
    main()
