from decimal import Decimal
from types import SimpleNamespace

from repro.full_development_evaluation import campaign_runner as runner
from repro.full_development_evaluation import campaign_phases as phases
from repro.full_development_evaluation import campaign_resume_amendment as amendment
from repro.full_development_evaluation import campaign_resume_v2 as resume_v2
from repro.full_development_evaluation import campaign_resume_final as resume_final


def test_campaign_cohort_is_exact_frozen_and_label_blind():
    manifest, ids, rows = runner.source_cohort()
    assert len(ids) == 24
    assert len(set(ids)) == 24
    assert set(ids) == set(rows)
    assert manifest['labels_accessed'] is False
    assert manifest['protected_test_labels_accessed'] is False
    assert manifest['question_set_sha256'] == runner.FROZEN_QUESTION_SET_SHA256


def test_campaign_budget_covers_every_arm_and_all_proof_slots():
    planner = (Decimal(runner.CAMPAIGN_CAP) - Decimal('0.05'))
    # Protocol's expected conservative schedule uses 24 planners, 72 unique
    # answer slots, and two bounded proof attempts for each of 24 abstentions.
    assert runner.CAMPAIGN_WORKING == Decimal('1.95')
    assert runner.PROOF_ATTEMPTS_PER_ABSTENTION == 2
    assert runner.MAX_PROOF_CALLS == 48
    assert runner.MAX_QUESTIONS * (1 + 3) + runner.MAX_PROOF_CALLS == 144
    assert 1 + 3 + runner.PROOF_ATTEMPTS_PER_ABSTENTION == 6
    assert planner > Decimal('0')


def test_campaign_freeze_receipt_has_only_run_scoped_budget():
    # Verify the immutable source receipt only; no provider or label access.
    manifest, ids, _ = runner.source_cohort()
    assert len(ids) == manifest['selection']['target_count'] == 24
    assert runner.CAMPAIGN_CAP == Decimal('2.00')
    assert runner.CAMPAIGN_RESERVE == Decimal('0.05')


def test_table_opportunity_receipt_is_label_blind_and_deterministic(tmp_path):
    run = tmp_path
    questions = [{'id': 'q1'}, {'id': 'q2'}]
    (run / 'FRESH_COHORT_MANIFEST.json').write_text(
        __import__('json').dumps({'selected_questions': questions}), encoding='utf-8')
    (run / 'protocol.json').write_text(__import__('json').dumps({'run_id': 'test'}), encoding='utf-8')
    (run / 'PLANNER_FREEZE.json').write_text(__import__('json').dumps({'plans': []}), encoding='utf-8')
    actual = run / 'actual_context_assembly'
    actual.mkdir()
    (actual / 'PROMPT_AND_EVIDENCE.jsonl').write_text('{}\n', encoding='utf-8')
    (actual / 'RETRIEVAL_AND_SELECTION_TRACE.jsonl').write_text('{}\n', encoding='utf-8')
    snippet = SimpleNamespace(node_id='table:row:r1', metadata={'attachment_type': 'verified_table_row_relation',
        'document_id': 'doc1'})
    contexts = {qid: {'D_P': SimpleNamespace(snippets=[]),
                      'F_P': SimpleNamespace(snippets=[snippet] if qid == 'q1' else [])}
                for qid in ('q1', 'q2')}
    traces = [
        {'question_id': 'q1', 'planner_queries': ['q1'],
         'table_candidate_audit': {'raw_table_candidates': [{'table_id': 't1'}],
             'structured_table_relations': [{'table_id': 't1', 'verified_partial_rows': 1}]},
         'F_table_append': [{'node_id': 'table:row:r1', 'decision': 'included'}]},
        {'question_id': 'q2', 'planner_queries': ['q2'],
         'table_candidate_audit': {'raw_table_candidates': [], 'structured_table_relations': []},
         'F_table_append': []},
    ]
    # The context builder's real source labels are D_P/F_P; the stage9
    # executor maps these to logical BD/BF after the table screen completes.
    prompt_records = [{'question_id': qid, 'arm': arm, 'evidence_sha256': f'{qid}-{arm}'}
        for qid in ('q1', 'q2') for arm in ('D_P', 'F_P')]
    receipt = phases._make_table_receipt(run, contexts, prompt_records, traces)
    assert receipt['selected_table_question_ids'] == ['q1']
    assert [r['status'] for r in receipt['questions']] == ['VERIFIED_AND_EXPOSED', 'NO_TABLE_OPPORTUNITY']
    assert receipt['questions'][0]['context_identity'] == {'BD': 'q1-D_P', 'BF': 'q1-F_P'}
    assert receipt['answers_generated'] is False and receipt['labels_read'] is False


def test_credit_gate_covers_remaining_schedule_not_unused_authorization():
    protocol = {'forecast': {'worst_case_usd': '1.697562624'}}
    assert amendment.remaining_schedule_exposure(protocol, Decimal('0')) == Decimal('1.697562624')
    assert amendment.remaining_schedule_exposure(protocol, Decimal('0.002')) == Decimal('1.695562624')
    assert amendment.remaining_schedule_exposure(protocol, Decimal('2')) == Decimal('0')


def test_resume_remaining_worst_uses_captured_base_schedule_and_all_proof_slots():
    protocol = {'question_ids': ['q1', 'q2'], 'proof_phase': {'tag': 'proof'}}
    entries = [{'question_id': 'q1', 'candidate': 'proof', 'status': 'completed'}]
    def frozen_base(_protocol, _entries, _completed):
        return Decimal('0.10')
    result = resume_v2.with_proof_liability(frozen_base, protocol, entries, 2, Decimal('0.01'))
    assert result == Decimal('0.13')


def test_final_resume_receipts_are_idempotent_and_keep_proof_liability(tmp_path):
    target = tmp_path / 'receipt.json'
    resume_final.write_once(target, {'run_id': 'frozen', 'value': 2})
    resume_final.write_once(target, {'run_id': 'frozen', 'value': 2})
    assert resume_final.read(target) == {'run_id': 'frozen', 'value': 2}
    protocol = {'question_ids': ['q1'], 'proof_phase': {'tag': 'proof'}}
    def base(_protocol, _entries, _completed):
        return Decimal('0.1')
    assert resume_final.remaining_with_proof(base, protocol, [], 2, Decimal('0.01')) == Decimal('0.12')
