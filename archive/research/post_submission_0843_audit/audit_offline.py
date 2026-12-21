"""Read-only production audit; labels are filtered by permitted IDs before use."""
import csv
from collections import Counter
from decimal import Decimal
import importlib.util
import json
from pathlib import Path
import re
import shutil
import statistics
import subprocess
import zipfile

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def hashed(path):
    import hashlib
    digest = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(1048576), b''):
            digest.update(block)
    return digest.hexdigest()


def save(name, value):
    path = OUT / name
    with path.open('x', encoding='utf-8') as stream:
        json.dump(value, stream, indent=2, ensure_ascii=False)


def table(name, rows):
    if not rows:
        return
    with (OUT / name).open('x', newline='', encoding='utf-8') as stream:
        writer = csv.DictWriter(stream, list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def normalize(text):
    return re.sub(r'\s+', ' ', str(text)).casefold().strip()


def flag(value):
    return str(value).strip().lower() in {'1', 'true', 'yes'}


def main():
    import pandas as pd
    spec = importlib.util.spec_from_file_location('official_wattbot_audit_score', ROOT / 'Score.py')
    scorer = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(scorer)
    split_path = ROOT / 'data/splits/retrieval_seed2026.json'
    split = read(split_path)
    lock_path = ROOT / 'outputs/research/LOCKED_DEV_EVAL_MANIFEST.json'
    locked = set(read(lock_path)['question_ids'])
    validation = set(split['validation'])
    permitted = set(split['development']) - locked
    assert len(locked) == 64 and len(validation) == 49 and len(permitted) == 132
    assert not permitted & validation
    trial = ROOT / 'outputs/submission/trial_01'
    freeze = read(trial / 'prediction_freeze.json')
    protocol = read(trial / 'protocol.json')
    assert len(freeze['predictions']) == 317
    checkpoint_hashes = {identifier: hashed(trial / 'questions' / (identifier + '.json')) for identifier in protocol['question_ids']}
    assert checkpoint_hashes == freeze['predictions']
    current_sources = {path: hashed(path) for path in protocol['source_hashes']}
    assert current_sources == protocol['source_hashes']
    baseline = OUT / 'baseline'
    baseline.mkdir(exist_ok=False)
    shutil.copyfile(ROOT / 'submission.csv', baseline / 'submission_0843.csv')
    with zipfile.ZipFile(baseline / 'prediction_source_receipts.zip', 'x', compression=zipfile.ZIP_DEFLATED) as archive:
        paths = list((trial / 'questions').glob('*.json'))
        paths += list((ROOT / 'wattbot').glob('*.py'))
        paths += [trial / name for name in ('protocol.json', 'prediction_freeze.json', 'checkpoint_hashes.json', 'allocation_authorization.json')]
        paths += [ROOT / 'Score.py', ROOT / 'data/raw/metadata.csv', ROOT / 'data/raw/test_Q.csv', Path(protocol['policy'])]
        journal = ROOT / 'outputs/research/backbone_api_budget/allocations/submission_trial_01'
        paths += list(journal.glob('*.json'))
        paths += list((trial / 'openrouter_return').glob('*.json'))
        paths += list((trial / 'openrouter_return/q145_recovery').glob('*.json'))
        for path in sorted(set(paths)):
            archive.write(path, path.relative_to(ROOT))
    manifest = {'reported_official_kaggle_score': .843, 'score_source': 'explicit user report; no Kaggle access or hidden-label score decomposition',
        'reported_leaderboard_range': [.963, .966], 'leaderboard_source': 'user-provided snapshot description, not independently fetched',
        'composite_score_not_answer_correctness': True, 'submission_sha256': hashed(ROOT / 'submission.csv'),
        'submission_size_bytes': (ROOT / 'submission.csv').stat().st_size, 'checkpoint_count': 317,
        'checkpoint_hashes': checkpoint_hashes, 'source_index_dataset_hashes': current_sources,
        'protocol_sha256': hashed(trial / 'protocol.json'), 'metadata_sha256': hashed(ROOT / 'data/raw/metadata.csv'),
        'test_dataset_sha256': hashed(ROOT / 'data/raw/test_Q.csv'), 'train_bank_sha256': hashed(ROOT / 'data/raw/train_QA.csv'),
        'scorer_sha256': hashed(ROOT / 'Score.py'), 'raw_scorer_sha256': hashed(ROOT / 'data/raw/Score.py'),
        'policy': {key: read(protocol['policy']).get(key) for key in ('primary_backbone', 'answer_head', 'source_span_selection', 'evidence_complete_selection', 'provisional')},
        'snapshot_sha256': hashed(baseline / 'prediction_source_receipts.zip'), 'snapshot': str((baseline / 'prediction_source_receipts.zip').relative_to(ROOT)),
        'git_status': subprocess.check_output(['git', 'status', '--short'], cwd=ROOT, text=True),
        'no_protected_labels_inspected': True, 'no_paid_inference': True}
    save('BASELINE_MANIFEST.json', manifest)
    exposure = []
    exposed_ids = set(read(lock_path)['exclusions'])
    for path in (ROOT / 'outputs').rglob('selection.json'):
        if OUT in path.parents or 'validation' in path.parts:
            continue
        data = read(path)
        ids = set(data.get('question_ids', []))
        exposed_ids.update(ids & permitted)
        exposure.append({'path': str(path.relative_to(ROOT)), 'sha256': hashed(path),
            'permitted_ids': sorted(ids & permitted), 'protected_overlap_count': len(ids & (locked | validation)),
            'question_text_or_answers_read': False})
    for path in (ROOT / 'outputs').rglob('inputs.json'):
        if OUT not in path.parents:
            exposure.append({'path': str(path.relative_to(ROOT)), 'sha256': hashed(path), 'contents_read': False})
    save('EXPOSURE_AUDIT.json', {'split_sha256': hashed(split_path), 'lock_sha256': hashed(lock_path),
        'locked_input_sha256': hashed(ROOT / 'outputs/research/LOCKED_DEV_EVAL_INPUTS.json'),
        'permitted_ids': sorted(permitted), 'locked_count': 64, 'frozen_validation_count': 49,
        'source_manifests': exposure, 'known_exposed_permitted_ids': sorted(exposed_ids & permitted),
        'policy': 'Historical exposed development may diagnose regressions, not independent validation. No protected inputs or predictions opened.'})
    gold = {}
    with (ROOT / 'data/raw/train_QA.csv').open(encoding='utf-8-sig', newline='') as stream:
        for row in csv.DictReader(stream):
            if row['id'] not in permitted:
                continue
            gold[row['id']] = {key: row.get(key, '') for key in ('id', 'question', 'answer_value', 'answer_unit', 'ref_id', 'supporting_materials',
                'Quote', 'Table', 'Figure', 'Math', 'is_NA', 'CrossPaper', 'Reconcile')}
    assert set(gold) == permitted
    records = []
    for base in (ROOT / 'outputs/research/linux_migration_20261115', ROOT / 'outputs/research/backbone_duel_20261114'):
        for path in base.rglob('questions/*.json'):
            if path.stem not in permitted:
                continue
            record = read(path)
            if isinstance(record, dict) and isinstance(record.get('submission'), dict):
                records.append((path, record))
    failures, recalls, metrics = [], [], []
    groups = {}
    for path, record in records:
        identifier = path.stem
        answer = record['submission']
        solution = gold[identifier]
        bits = scorer.row_bits(solution, answer)
        precision, recall, f1 = scorer.ref_prf(solution['ref_id'], answer['ref_id'])
        row_score = scorer.score(pd.DataFrame([solution]), pd.DataFrame([answer]), 'id', verbose=False)
        native = record.get('native_evidence', record.get('evidence', []))
        if not isinstance(native, list):
            native = []
        packets = record.get('evidence', [])
        docs = {packet.get('doc_id') for packet in native if isinstance(packet, dict)}
        proof_docs = {packet.get('doc_id') for packet in packets if isinstance(packet, dict)}
        gold_docs = set(scorer.canon_refs(solution['ref_id'])) - {'is_blank'}
        corpus_text = ' '.join(normalize(packet.get('text', '')) for packet in native if isinstance(packet, dict))
        material = normalize(solution['supporting_materials'])
        quoted = re.findall(r'"([^"\n]{20,})"', solution['supporting_materials'])
        quote_present = any(normalize(quote) in corpus_text for quote in quoted) if quoted else None
        value_string_present = normalize(solution['answer_value']) in corpus_text if not scorer.is_blank(solution['answer_value']) else None
        doc_recall = len(gold_docs & docs) / len(gold_docs) if gold_docs else None
        issues = [issue for attempt in record.get('proof_attempts', []) for issue in attempt.get('issues', [])]
        issue_text = json.dumps(issues, ensure_ascii=False)
        failure_kind = 'pass'
        earliest = 'not_established'
        confidence = 'unproven_stage'
        if not bits['val']:
            failure_kind = 'false_abstention' if scorer.is_blank(answer['answer_value']) and not scorer.is_blank(solution['answer_value']) else 'wrong_answer'
            if gold_docs and not gold_docs & docs:
                earliest = 'native_selected_context_missing_gold_document'
                confidence = 'observed_post_selection_absence_not_initial_retrieval_failure'
            elif re.search('cell|header|table|unit', issue_text, re.I):
                earliest = 'operand_or_header_binding'
                confidence = 'proof_rejection_observed; earliest_upstream_loss_not_fully_logged'
            elif record.get('facts') and bits['val'] is False:
                earliest = 'evidence_selection_or_scope'
                confidence = 'source_membership_does_not_establish_semantic_scope'
            elif quote_present:
                earliest = 'evidence_selection_or_later'
                confidence = 'gold_quoted_passage_observed_in_native_selected_context'
        elif f1 < 1:
            failure_kind = 'citation_error'
            earliest = 'citation_selection_or_gold_reference_coverage'
            confidence = 'official_reference_mismatch; scientific_invalidity_not_established'
        cohort = str(path.parent.parent.relative_to(ROOT))
        metrics.append({'id': identifier, 'cohort': cohort, 'value_correct': bool(bits['val']), 'official_score': row_score,
            'citation_f1': f1, 'false_abstention': failure_kind == 'false_abstention',
            'false_answer_on_na': scorer.is_blank(solution['answer_value']) and not scorer.is_blank(answer['answer_value']),
            'flags': {name: flag(solution[name]) for name in ('Quote', 'Table', 'Figure', 'Math', 'is_NA', 'CrossPaper', 'Reconcile')}})
        groups.setdefault(cohort, []).append((solution, answer))
        recalls.append({'id': identifier, 'cohort': cohort, 'record_path': str(path.relative_to(ROOT)),
            'initial_candidate_document_recall': 'not_logged', 'pre_reranking_passage_recall': 'not_logged',
            'native_selected_context_gold_doc_recall': doc_recall,
            'proof_packet_gold_doc_recall': len(gold_docs & proof_docs) / len(gold_docs) if gold_docs else None,
            'exact_quoted_gold_passage_present_in_native_context': quote_present,
            'literal_gold_value_present_proxy': value_string_present,
            'all_required_operands_correct': 'not_independently_labelled', 'gold_docs': sorted(gold_docs),
            'native_docs': sorted(docs - {None}), 'proof_issue_summary': issue_text[:3000]})
        if failure_kind != 'pass':
            failures.append({'id': identifier, 'cohort': cohort, 'record_path': str(path.relative_to(ROOT)),
                'failure': failure_kind, 'predicted_value': answer['answer_value'], 'gold_value': solution['answer_value'],
                'gold_refs': solution['ref_id'], 'predicted_refs': answer['ref_id'], 'official_score': row_score,
                'citation_f1': f1, 'earliest_observable_stage': earliest, 'stage_certainty': confidence,
                'native_gold_document_recall': doc_recall, 'exact_gold_quote_in_native_context': quote_present,
                'proof_issues': issue_text[:2500], 'exposure': 'historical_development_now_exposed'})
    table('DEVELOPMENT_FAILURES.csv', failures)
    table('DEVELOPMENT_EVIDENCE_RECALL.csv', recalls)
    group_results = {}
    for cohort, pairs in groups.items():
        group_rows = [metric for metric in metrics if metric['cohort'] == cohort]
        official = scorer.score(pd.DataFrame([pair[0] for pair in pairs]), pd.DataFrame([pair[1] for pair in pairs]), 'id', verbose=False)
        per_type = {}
        for name in ('Quote', 'Table', 'Figure', 'Math', 'is_NA', 'CrossPaper', 'Reconcile'):
            selected = [pair for pair in pairs if flag(pair[0][name])]
            strata = [metric for metric in group_rows if metric['flags'][name]]
            per_type[name] = {'n': len(selected), 'official_score': scorer.score(pd.DataFrame([pair[0] for pair in selected]),
                pd.DataFrame([pair[1] for pair in selected]), 'id', verbose=False) if selected else None,
                'answer_correctness': statistics.mean(metric['value_correct'] for metric in strata) if strata else None,
                'citation_f1': statistics.mean(metric['citation_f1'] for metric in strata) if strata else None}
        group_results[cohort] = {'n': len(pairs), 'official_score': official,
            'answer_correctness': statistics.mean(metric['value_correct'] for metric in group_rows),
            'citation_f1': statistics.mean(metric['citation_f1'] for metric in group_rows),
            'false_abstentions': sum(metric['false_abstention'] for metric in group_rows),
            'per_type_overlapping': per_type, 'independent_generalization': False}
    save('DEVELOPMENT_METRICS.json', group_results)
    counterfactuals = []
    for identifier, solution in gold.items():
        perfect = dict(solution, explanation='Analytical gold-control; not deployable inference', ref_url='is_blank' if scorer.is_blank(solution['answer_value']) else 'source', supporting_materials=solution['supporting_materials'])
        baseline_score = scorer.score(pd.DataFrame([solution]), pd.DataFrame([perfect]), 'id', verbose=False)
        assert baseline_score == 1
        for name in ('wrong_value', 'wrong_citations', 'false_abstention_or_unsupported_answer', 'numeric_scale_x1000', 'Boolean_word', 'range_to_pair', 'dirty_optional_evidence'):
            altered = dict(perfect)
            if name == 'wrong_value':
                altered['answer_value'] = 'deliberately wrong diagnostic'
            elif name == 'wrong_citations':
                altered['ref_id'] = '["nonexistent_diagnostic_source"]'
            elif name == 'false_abstention_or_unsupported_answer':
                altered.update(answer_value='1' if scorer.is_blank(solution['answer_value']) else 'is_blank', ref_id='is_blank', ref_url='is_blank', supporting_materials='is_blank')
            elif name == 'numeric_scale_x1000':
                try:
                    altered['answer_value'] = str(Decimal(solution['answer_value']) * 1000)
                except Exception:
                    continue
            elif name == 'Boolean_word':
                if not re.match(r'^True or False', solution['question'], re.I) or solution['answer_value'] not in {'0', '1'}:
                    continue
                altered['answer_value'] = 'True' if solution['answer_value'] == '1' else 'False'
            elif name == 'range_to_pair':
                if scorer.listish_kind(solution['answer_value']) != 'range':
                    continue
                altered['answer_value'] = '(' + solution['answer_value'][1:-1] + ')'
            elif name == 'dirty_optional_evidence':
                if not scorer.is_blank(solution['answer_value']):
                    continue
                altered.update(ref_url='fabricated diagnostic URL', supporting_materials='fabricated diagnostic text')
            score = scorer.score(pd.DataFrame([solution]), pd.DataFrame([altered]), 'id', verbose=False)
            counterfactuals.append({'id': identifier, 'mutation': name, 'gold_control_score': baseline_score,
                'counterfactual_score': score, 'marginal_loss': baseline_score - score,
                'analytical_oracle_not_production': True})
    table('SCORER_COUNTERFACTUALS.csv', counterfactuals)
    test_rows, risks, provider_counts = {}, [], Counter()
    with (ROOT / 'data/raw/test_Q.csv').open(encoding='utf-8-sig', newline='') as stream:
        test_rows = {row['id']: row for row in csv.DictReader(stream)}
    for identifier in protocol['question_ids']:
        record = read(trial / 'questions' / (identifier + '.json'))
        flags, observations = [], []
        issues = [issue for attempt in record.get('proof_attempts', []) for issue in attempt.get('issues', [])]
        issue_text = json.dumps(issues, ensure_ascii=False)
        question = test_rows[identifier]['question']
        blank = scorer.is_blank(record['submission']['answer_value'])
        if blank:
            flags.append('possible_false_abstention')
            observations.append('Scientific refusal observed; hidden answerability unknown')
        if record.get('verification') == 'unverified_native_fallback' and not blank:
            flags.append('unsupported_answer_risk')
            observations.append('Native fallback not accepted by source-bound proof; not a confirmed wrong answer')
        for pattern, name in [(r'cell|table|header', 'table_row_column_or_header_risk'), (r'unit|scale|dimension', 'arithmetic_or_unit_risk'),
                (r'operand|number|value', 'missing_operand_risk'), (r'scope|year|scenario|request.rate', 'source_scope_year_risk'),
                (r'figure|chart|image|equation|formula', 'visual_equation_extraction_risk'), (r'missing|insufficient', 'evidence_selection_or_retrieval_risk')]:
            if re.search(pattern, issue_text, re.I):
                flags.append(name)
                observations.append('Proof issues match ' + pattern)
        if re.search(r'figure|chart|plot|equation|formula', question, re.I):
            flags.append('visual_equation_requirement_risk')
        if re.search(r'compare|reconcile|across.*(?:paper|stud)|different.*(?:paper|stud)', question, re.I):
            flags.append('cross_paper_completeness_risk')
        refs = set(scorer.canon_refs(record['submission']['ref_id'])) - {'is_blank'}
        facts_docs = {fact.get('doc_id') for fact in record.get('facts', [])}
        if facts_docs and not refs <= facts_docs:
            flags.append('citation_provenance_review')
            observations.append('Citation set contains IDs outside selected fact docs; support-facts may justify them')
        try:
            from wattbot.submission_csv import validate_value
            validate_value(record['submission']['answer_value'], question, record.get('answer_type'))
        except Exception as error:
            flags.append('serialization_defect')
            observations.append(str(error))
        calls = record.get('native_calls', []) + record.get('scientific_calls', [])
        providers = sorted({call.get('provider', 'unrecorded') for call in calls})
        models = sorted({call.get('model', 'unrecorded') for call in calls})
        provider_counts.update(providers)
        risks.append({'id': identifier, 'risk_flags': ';'.join(sorted(set(flags))) or 'no_obvious_risk',
            'classification_is_not_gold_error': True, 'abstain': blank, 'verification': record.get('verification'),
            'selected_evidence_count': len(record.get('evidence', [])), 'native_context_count': len(record.get('native_evidence', [])),
            'initial_candidate_recall': 'unobservable_without_hidden_gold_and_preselection_trace',
            'proof_issue_summary': issue_text[:2500], 'observations': '; '.join(observations),
            'providers': ';'.join(providers), 'models': ';'.join(models), 'record_sha256': checkpoint_hashes[identifier]})
    table('TEST_RISK_FLAGS.csv', risks)
    save('AUDIT_SUMMARY.json', {'development_prediction_versions': len(records), 'unique_permitted_development_ids': len({path.stem for path, _ in records}),
        'historical_failure_versions': len(failures), 'test_risk_counts': dict(Counter(risk for row in risks for risk in row['risk_flags'].split(';'))),
        'test_abstentions': sum(row['abstain'] for row in risks), 'question_counts_by_serving_provider_in_any_call': dict(provider_counts),
        'counterfactuals': {name: {'n': len(items), 'mean_marginal_loss': statistics.mean(item['marginal_loss'] for item in items)}
            for name in {item['mutation'] for item in counterfactuals} for items in [[item for item in counterfactuals if item['mutation'] == name]]},
        'no_new_inference': True, 'protected_answers_not_used': True})
    print(json.dumps(read(OUT / 'AUDIT_SUMMARY.json'), indent=2))


if __name__ == '__main__':
    main()
