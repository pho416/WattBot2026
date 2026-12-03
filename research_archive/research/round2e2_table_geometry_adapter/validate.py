"""Reproduce source-to-proof receipts only. No inference, retrieval or label reads."""
from copy import deepcopy
from dataclasses import asdict
from functools import partial
import csv
import json
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'tests'))

from wattbot.common import file_hash
from wattbot.contracts import ContractError, EvidenceError, EvidencePacket, Question, SourceSpan
from wattbot.corpus import Corpus
from wattbot.kohaku_recovery import recover_geometry_tables
from wattbot.operand_verification import verify_operand_bindings
from wattbot.pdf_tables import extract_table_packets
from wattbot.scientific import proof_prompt
from wattbot.source_selection import evaluate_source_bound, source_prompt, SPAN_SYSTEM
from wattbot.table_geometry import numeric_cell_binding
from test_table_geometry import allowed_question, q222_proof, test_opt_in_production_proof_recovery_without_inference


def read(path):
    return json.loads(path.read_text())


def dump(name, value):
    (OUT / name).write_text(json.dumps(value, indent=2, ensure_ascii=False) + '\n')


def packet(source):
    data = deepcopy(source)
    data['spans'] = [SourceSpan(**span) for span in data['spans']]
    return EvidencePacket(**data)


def outcome(raw, question, sources):
    try:
        proof = evaluate_source_bound(ROOT, raw, question, sources)
        assessment = verify_operand_bindings(question, proof, sources) if proof else None
        return {'accepted': proof is not None, 'submission': proof['submission'] if proof else None,
                'proof': proof, 'operand_assessment': assessment, 'error': ''}
    except (EvidenceError, ContractError) as exc:
        return {'accepted': False, 'submission': None, 'error': str(exc),
                'operand_assessment': getattr(exc, 'operand_binding_assessment', None)}


def main():
    question = allowed_question('q222')
    pdf = ROOT / 'data/papers/gao2025.pdf'
    sha = file_hash(pdf)
    assert sha == 'b9f2d340332db8ad0dcfb12ba3b3605a8801800c06df9dde51123e261bdbd2d8'
    adapted = extract_table_packets(pdf, 'gao2025', 21, sha, geometry_adapter=True)[0]
    raw = q222_proof(adapted)
    correct = outcome(raw, question, [adapted])
    assert correct['accepted'], correct['error']
    dump('ADAPTED_TABLE_PACKET.json', asdict(adapted))
    dump('Q222_CORRECT_PROOF.json', {'question': asdict(question), 'raw_proof': raw, **correct,
                                    'paid_calls': 0, 'answer_accuracy_measured': False})
    annotation = numeric_cell_binding(adapted, 0, 5)
    dump('FOOTNOTE_BINDING.json', annotation)
    historical = read(ROOT / 'outputs/research/round2b_paired_pilot/predictions/B/q222.json')
    wrong = outcome(historical['proof_attempts'][-1]['raw_proof'], question,
                    [packet(s) for s in historical['evidence']])
    assert not wrong['accepted']
    dump('Q222_WRONG_SOURCE_REJECTION.json', wrong)

    variants = read(ROOT / 'outputs/research/round2d_operand_followup/VARIANT_TRACES.json')
    sources = [packet(s) for s in variants['q222_A']['final_evidence']]
    snapshots = [asdict(s) for s in sources]
    corpus = Corpus([], {s.doc_id: {'source_sha256': s.source_sha256} for s in sources}, ROOT / 'data/papers')
    from wattbot.api_budget import ModelLimit
    protocol = read(ROOT / 'outputs/submission/trial_01/protocol.json')
    limits = ModelLimit(**protocol['limits'])
    def request(prompt):
        return limits.request({'model': limits.model, 'messages': [
            {'role': 'system', 'content': SPAN_SYSTEM}, {'role': 'user', 'content': prompt}],
            'max_tokens': limits.max_output_tokens, 'temperature': 0,
            'response_format': {'type': 'json_object'}, 'provider': {'max_price': {'request': '0'}}})
    extra, context = recover_geometry_tables(question, corpus, sources, {},
        prompt_builder=partial(source_prompt, ROOT), request_check=request)
    assert adapted.id in context['selected_ids']
    assert [asdict(s) for s in sources] == snapshots
    correct_in_context = outcome(raw, question, sources + extra)
    assert correct_in_context['accepted']
    context.update({'existing_packet_count': len(sources), 'existing_packets_unchanged': True,
                    'adapter_prompt_bytes': len(proof_prompt(question, [adapted]).encode('utf-8')),
                    'source_to_proof_acceptance_with_saved_A': correct_in_context['accepted'],
                    'actual_model_tokens': 'NOT_MEASURED_NO_INFERENCE'})
    rendered = source_prompt(ROOT, question, sources + extra)
    body, reservation = request(rendered)
    request_bytes = len(json.dumps(body, ensure_ascii=False).encode('utf-8'))
    context.update({'source_prompt_bytes': len(rendered.encode('utf-8')),
                    'request_bytes': request_bytes, 'guarded_input_token_upper_bound': request_bytes + 8192,
                    'guarded_total_with_output': request_bytes + 8192 + limits.max_output_tokens,
                    'configured_limits': asdict(limits), 'request_guard_passed': True,
                    'hypothetical_reservation_not_billed': str(reservation)})
    dump('CONTEXT_RECEIPT.json', context)

    # Record the actual optional head's recovery path with a saved six-packet A
    # follow-up and deterministic completions. This measures wiring, not accuracy.
    import pytest
    import wattbot.kohaku_production as production
    captured = []
    original_refine = production.KohakuWattBot.refine_native
    async def record_refine(*args, **kwargs):
        result = await original_refine(*args, **kwargs)
        captured.append(result[0])
        return result
    with tempfile.TemporaryDirectory() as temporary, pytest.MonkeyPatch.context() as monkeypatch:
        monkeypatch.setattr(production.KohakuWattBot, 'refine_native', record_refine)
        test_opt_in_production_proof_recovery_without_inference(Path(temporary), monkeypatch, adapted, True, 6)
    dump('OFFLINE_OPT_IN_INTEGRATION.json', {'paid_calls': 0, 'completions': 'deterministic offline fixtures',
        'submission': captured[0]['submission'], 'recovery_trace': captured[0]['recovery_trace'],
        'operand_assessment': captured[0]['operand_binding_verification'],
        'model_generated_answer_accuracy': 'NOT_MEASURED'})

    # Re-evaluate only the already exposed question-only inputs and saved proofs.
    ids = {'q133', 'q243', 'q135', 'q213', 'q291', 'q338'}
    split = read(ROOT / 'data/splits/retrieval_seed2026.json')
    locked = read(ROOT / 'outputs/research/LOCKED_DEV_EVAL_MANIFEST.json')
    assert ids <= set(split['development']) - set(locked['question_ids'])
    assert not ids & set(split['validation'])
    questions = {}
    for relative in ['round2b_paired_pilot/inputs.json',
                     'linux_migration_20261115/production_serialized_development/inputs.json',
                     'backbone_duel_20261114/inputs.json', 'backbone_duel_20261114/confirmation/inputs.json',
                     'backbone_duel_20261114/answer_head/inputs.json']:
        for row in read(ROOT / 'outputs/research' / relative):
            if row['id'] in ids:
                questions[row['id']] = Question.from_dict(row)
    assert set(questions) == ids
    paths = {'q133': 'round2b_paired_pilot/predictions/B/q133.json',
             'q243': 'round2b_paired_pilot/predictions/B/q243.json',
             'q135': 'linux_migration_20261115/production_serialized_development/questions/q135.json',
             'q213': 'linux_migration_20261115/production_serialized_development/questions/q213.json',
             'q291': 'linux_migration_20261115/production_serialized_development/questions/q291.json',
             'q338': 'linux_migration_20261115/pdf_table_ablation/questions/q338.json'}
    # The prior receipt supplies the baseline, never an answer label for inference.
    with (ROOT / 'outputs/research/round2e_operand_verification/OFFLINE_REGRESSION_RESULTS.csv').open() as stream:
        prior = {r['id']: r for r in csv.DictReader(stream) if r['id'] in ids}
    regressions = {}
    for identifier in sorted(ids):
        record = read(ROOT / 'outputs/research' / paths[identifier])
        evidence = [packet(s) for s in variants[identifier + '_A']['final_evidence']]
        before = [asdict(s) for s in evidence]
        result = outcome(record['proof_attempts'][-1]['raw_proof'], questions[identifier], evidence)
        assert result['accepted'], result['error']
        assert result['submission']['answer_value'] == prior[identifier]['candidate_value']
        assert result['submission']['ref_id'] == prior[identifier]['candidate_citations']
        assert [asdict(s) for s in evidence] == before
        regressions[identifier] = {'accepted': True, 'submission': result['submission'],
            'operand_status': result['operand_assessment']['status'], 'matches_previous_receipt': True,
            'source_packets_unchanged': True}
    dump('SAVED_PROOF_REGRESSIONS.json', regressions)

    before = read(OUT / 'BEFORE.json')
    changed = {p: {'before_sha256': sha, 'after_sha256': file_hash(ROOT / p)}
               for p, sha in before.items() if file_hash(ROOT / p) != sha}
    assert set(changed) == {'wattbot/corpus.py', 'wattbot/pdf_tables.py', 'wattbot/scientific.py',
                            'wattbot/operand_verification.py', 'wattbot/kohaku_recovery.py', 'wattbot/kohaku_production.py'}
    protocol = read(ROOT / 'outputs/submission/trial_01/protocol.json')
    policy_path = Path(protocol['policy'])
    policy = read(policy_path)
    assert file_hash(policy_path) == protocol['policy_sha256']
    flags = {flag: policy.get(flag, False) for flag in ['question_page_recovery', 'scope_operand_selection',
             'operand_query_fallback', 'source_operand_verification', 'table_geometry_adapter']}
    assert not any(flags.values())
    baseline = read(ROOT / 'outputs/research/post_submission_0843_audit/BASELINE_MANIFEST.json')
    # Integrity hashing only; checkpoint answer contents and protected labels are not parsed.
    checkpoints = baseline['checkpoint_hashes']
    assert all(file_hash(ROOT / 'outputs/submission/trial_01/questions' / (identifier + '.json')) == sha
               for identifier, sha in checkpoints.items())
    pinned = {p: file_hash(Path(p)) == sha for p, sha in baseline['source_index_dataset_hashes'].items()
              if '/data/' in p or p.endswith('/Score.py') or p.endswith('.db')}
    assert all(pinned.values())
    assert file_hash(pdf) == sha
    additions = ['wattbot/table_geometry.py', 'tests/test_table_geometry.py',
                 'outputs/research/round2e2_table_geometry_adapter/validate.py']
    dump('SOURCE_CHANGE_MANIFEST.json', {'changed_sources': changed,
        'added_sources': {p: file_hash(ROOT / p) for p in additions},
        'preserved_sources_and_ledgers': {p: sha for p, sha in before.items() if p not in changed},
        'checkpoint_hashes_verified': len(checkpoints), 'pinned_source_index_dataset_hashes_verified': len(pinned),
        'active_policy_sha256': file_hash(policy_path), 'production_experimental_flags': flags,
        'changed_functions': {
            'wattbot/table_geometry.py': ['page_lines', 'horizontal_rules', 'table_regions', 'column_bands',
                'local_context', 'geometry_packet', 'validate_geometry_packet', 'numeric_cell_binding'],
            'wattbot/pdf_tables.py': ['extract_table_packets', 'validate_table_packet'],
            'wattbot/corpus.py': ['Corpus.recover_tables'],
            'wattbot/scientific.py': ['fact_value', 'proof_prompt'],
            'wattbot/operand_verification.py': ['source_descriptor', 'verify_operand_bindings'],
            'wattbot/kohaku_recovery.py': ['recover_geometry_tables'],
            'wattbot/kohaku_production.py': ['KohakuWattBot.__init__', 'KohakuWattBot.refine_native']},
        'paid_calls': 0, 'reindexing': False, 'model_downloads': False, 'labels_parsed': False})
    dump('VALIDATION_RESULT.json', {'table_structure': 'PASS', 'footnote_binding': 'PASS',
        'q222_correct_proof': 'ACCEPT', 'wrong_source_rejection': 'PASS',
        'saved_proof_regressions': len(regressions), 'context_contract': 'PASS',
        'production_default_off': True, 'paid_calls': 0, 'llm_answer_accuracy': 'NOT_MEASURED'})
    print('PASS: original PDF -> geometry -> footnote -> two source operands -> existing numeric/source proof')
    print('PASS: wrong-source rejection; six saved correct proofs unchanged; bounded context; production OFF')
    print('Preserved:', len(checkpoints), 'checkpoint hashes;', len(pinned), 'source/index/dataset hashes')


if __name__ == '__main__':
    main()
