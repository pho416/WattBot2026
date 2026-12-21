"""Permitted saved-proof/source checks only; no retrieval, completion or labels passed to inference."""
import csv
from copy import deepcopy
import json
from pathlib import Path

from wattbot.common import file_hash
from wattbot.contracts import ContractError, EvidenceError, EvidencePacket, Question, SourceSpan
from wattbot.operand_verification import identifier_present, verify_operand_bindings
from wattbot.source_selection import evaluate_source_bound


ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
PRIOR = ROOT / 'outputs/research/round2d_operand_followup'
PILOT = ROOT / 'outputs/research/round2b_paired_pilot'


def read(path):
    return json.loads(path.read_text())


def packet(raw):
    data = dict(raw)
    data['spans'] = [SourceSpan(**span) for span in data['spans']]
    return EvidencePacket(**data)


def outcome(question, raw, sources, enabled):
    try:
        result = evaluate_source_bound(ROOT, deepcopy(raw), question, sources)
        if enabled and result is not None:
            result['operand_binding_verification'] = verify_operand_bindings(question, result, sources)
        return {'accepted': result is not None, 'value': result['submission']['answer_value'] if result else None,
                'citations': result['submission']['ref_id'] if result else None,
                'assessment': result.get('operand_binding_verification') if result else None, 'error': ''}
    except (EvidenceError, ContractError, ValueError) as exc:
        return {'accepted': False, 'value': None, 'citations': None, 'error': str(exc),
                'assessment': getattr(exc, 'operand_binding_assessment', None)}


def main():
    ids = {'q222', 'q243', 'q133', 'q338', 'q135', 'q213', 'q291'}
    split = read(ROOT / 'data/splits/retrieval_seed2026.json')
    locked = read(ROOT / 'outputs/research/LOCKED_DEV_EVAL_MANIFEST.json')
    assert ids <= set(split['development']) - set(locked['question_ids'])
    assert not ids & set(split['validation'])
    questions = {}
    with (ROOT / 'data/raw/train_QA.csv').open(encoding='utf-8-sig') as stream:
        for row in csv.DictReader(stream):
            if row['id'] in ids:
                questions[row['id']] = Question.from_dict({key: row[key] for key in ['id', 'question', 'answer_unit']})
    trajectories = read(PRIOR / 'VARIANT_TRACES.json')
    records = {identifier: read(PILOT / 'predictions/B' / (identifier + '.json')) for identifier in ['q222', 'q243', 'q133']}
    for summary in read(ROOT / 'outputs/research/round2c_evidence_chain_diagnosis/EXPOSED_DEVELOPMENT_TRACES.json'):
        if summary['id'] not in records:
            records[summary['id']] = read(ROOT / summary['record_path'])
    experiments = []
    for identifier in sorted(ids - {'q222'}):
        experiments.append((identifier, 'saved_proof_on_unchanged_A_context',
            records[identifier]['proof_attempts'][-1]['raw_proof'],
            [packet(source) for source in trajectories[identifier + '_A']['final_evidence']]))
    original = records['q222']
    experiments.append(('q222', 'historical_wrong_cells_on_historical_B_context',
                         original['proof_attempts'][-1]['raw_proof'], [packet(source) for source in original['evidence']]))
    sources = [packet(source) for source in trajectories['q222_A']['final_evidence']]
    wrong = next(source for source in sources if source.id == 'kohaku:luccioni2025c:sec11:p12')
    lines = wrong.text.splitlines()
    header = next(index + 1 for index, line in enumerate(lines) if 'GHG Emissions' in line)
    def fact(identifier, label, value):
        line = next(index + 1 for index, text in enumerate(lines) if label in text)
        return {'id': identifier, 'evidence_id': wrong.id, 'lines': [line, line], 'unit_lines': [header, header],
                'value': value, 'unit': 'tCO2e', 'scope_rationale': 'Source row asserted as requested reported training emissions.'}
    raw_wrong = {'status': 'answer', 'answer_type': 'scalar', 'facts': [fact('numerator', 'Gemma', '131'), fact('denominator', 'BLOOM', '30')],
                 'expression': {'op': 'divide', 'args': [{'fact': 'numerator'}, {'fact': 'denominator'}]},
                 'explanation': 'Recorded wrong-source arithmetic reproduced with source line bindings, not new inference.'}
    experiments.append(('q222', 'analytical_wrong_native_rows_on_fixed_A_context', raw_wrong, sources))
    correct = next(source for source in sources if source.doc_id == 'gao2025' and '1,247.61' in source.text)
    correct_lines = correct.text.splitlines()
    numerator_line = next(index + 1 for index, text in enumerate(correct_lines) if 'Google Gemma2' in text)
    denominator_line = next(index + 1 for index, text in enumerate(correct_lines) if 'BigScience BLOOM' in text)
    unit_start = next(index + 1 for index, text in enumerate(correct_lines) if 'Metric tons' in text)
    unit_end = next(index + 1 for index, text in enumerate(correct_lines) if 'equivalent (tCO2e)' in text)
    raw_correct = deepcopy(raw_wrong)
    for selected, line, value in zip(raw_correct['facts'], [numerator_line, denominator_line], ['1247.61', '50.5']):
        selected.update(evidence_id=correct.id, lines=[line, line], unit_lines=[unit_start, unit_end], value=value)
    raw_correct['explanation'] = 'Analytical permitted source counterfactual; not a generated prediction.'
    experiments.append(('q222', 'oracle_correct_native_rows_fixed_A_context_NOT_INFERENCE', raw_correct, sources))
    rows, details = [], {}
    for identifier, experiment, raw, sources in experiments:
        base = outcome(questions[identifier], raw, sources, False)
        candidate = outcome(questions[identifier], raw, sources, True)
        rows.append({'id': identifier, 'experiment': experiment, 'baseline_accepted': base['accepted'],
                     'candidate_accepted': candidate['accepted'], 'baseline_value': base['value'], 'candidate_value': candidate['value'],
                     'baseline_citations': base['citations'], 'candidate_citations': candidate['citations'],
                     'candidate_status': (candidate['assessment'] or {}).get('status', 'upstream_rejected'),
                     'baseline_error': base['error'], 'candidate_error': candidate['error'],
                     'paid_calls': 0, 'answer_accuracy_effect': 'NOT_MEASURED', 'context_changed': False})
        details[experiment + '_' + identifier] = {'baseline': base, 'candidate': candidate}
        print(identifier, experiment, base['accepted'], candidate['accepted'], candidate['error'][:180])
    with (OUT / 'OFFLINE_REGRESSION_RESULTS.csv').open('w', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    (OUT / 'BINDING_ASSESSMENTS.json').write_text(json.dumps(details, indent=2) + '\n')
    (OUT / 'Q222_ROLE_OBSERVATIONS.json').write_text(json.dumps({
        'observations_are_analytical_not_predictions': True,
        'correct_model_identity': identifier_present('Gemma2', correct_lines[numerator_line - 1]),
        'correct_denominator_identity': identifier_present('BLOOM', correct_lines[denominator_line - 1]),
        'wrong_model_identity_rejected': not identifier_present('Gemma2', next(line for line in lines if 'Gemma' in line)),
        'original_denominator_token': correct_lines[denominator_line - 1],
        'upstream_numeric_fidelity_blocker': '50.5a attached footnote is not an existing NUMBER token',
        'new_context_hash': file_hash(PRIOR / 'VARIANT_TRACES.json'),
        'actual_model_tokens': 'UNKNOWN_NO_NEW_INFERENCE', 'native_searches': 0, 'paid_calls': 0}, indent=2) + '\n')


if __name__ == '__main__':
    main()
