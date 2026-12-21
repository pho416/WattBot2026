"""Freeze an offline, label-blind Option C development cohort and inventory.

This utility reads only question IDs/text and pre-answer metadata from train_QA,
plus historical question-ID manifests. It never loads answer or scoring columns
and performs no model/provider calls. Outputs are immutable once created.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / 'outputs/research/full_development_evaluation'
EXPERIMENT_ID = 'full_development_evaluation_option_c_v1'
STAGE9_RUN = ROOT / 'outputs/research/stage9_native_ab/stage9_native_ab_20261122T021512Z_4e7622ab'
MULTIARM_RUN = ROOT / 'outputs/research/stage9_b_bd_bf_native/stage9_b_bd_bf_253cc83f_666bd47f'
PARENT_RUN = ROOT / 'outputs/research/stage9_b_bd_bf_native/stage9_b_bd_bf_6c73eac10516'
LOCKED = ROOT / 'outputs/research/LOCKED_DEV_EVAL_MANIFEST.json'
SOURCE_COLUMNS = [
    'id', 'question', 'answer_unit', 'Table', 'Figure', 'Math',
    'CrossPaper', 'Reconcile', 'Cohort', 'is_NA',
]


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def canonical(value) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
                      separators=(',', ':')).encode('utf-8')


def truth(value: object) -> bool:
    return str(value).strip().casefold() in {'1', 'true', 'yes', 'y'}


def metadata_record(row) -> dict:
    return {k: str(getattr(row, k, '') or '') for k in SOURCE_COLUMNS}


def is_boolean(row: dict) -> bool:
    return row['answer_unit'].strip().casefold() == 'is_blank' and 'true or false' in row['question'].casefold()


def stable_rank(seed: str, qid: str) -> str:
    return sha(f'{seed}|{qid}'.encode('utf-8'))


def build_freeze() -> tuple[dict, dict, list[dict]]:
    stage9_manifest_path = STAGE9_RUN / 'FRESH_COHORT_MANIFEST.json'
    stage9_manifest = json.loads(stage9_manifest_path.read_text(encoding='utf-8-sig'))
    multiarm_manifest_path = MULTIARM_RUN / 'FRESH_COHORT_MANIFEST.json'
    multiarm_manifest = json.loads(multiarm_manifest_path.read_text(encoding='utf-8-sig'))
    parent_manifest_path = PARENT_RUN / 'FRESH_COHORT_MANIFEST.json'
    parent_manifest = json.loads(parent_manifest_path.read_text(encoding='utf-8-sig'))
    locked = json.loads(LOCKED.read_text(encoding='utf-8-sig'))

    eligible = set(stage9_manifest['eligible_question_ids_sorted'])
    previously_scored = set(stage9_manifest['selected_question_ids'])
    latest_scored = set(multiarm_manifest['question_ids'])
    if previously_scored & latest_scored:
        raise ValueError('Historical Stage 9 and latest B/BD/BF cohorts overlap')
    residual_ids = sorted(eligible - previously_scored - latest_scored)
    if len(residual_ids) != 31:
        raise ValueError(f'Expected manifest-derived 31-question residual pool; found {len(residual_ids)}')

    # Explicitly exclude any labels from the read: pandas receives only these
    # columns. Answer, answer_value, ref_id and explanation are not requested.
    frame = pd.read_csv(ROOT / 'data/raw/train_QA.csv', dtype=str,
                        usecols=SOURCE_COLUMNS, keep_default_na=False)
    by_id = {str(row.id): metadata_record(row) for row in frame.itertuples(index=False)}
    if len(by_id) != len(frame) or any(qid not in by_id for qid in residual_ids):
        raise ValueError('Question metadata missing or IDs duplicated in authorized development pool')

    rows = [by_id[qid] for qid in residual_ids]
    seed_basis = f"{stage9_manifest['eligible_pool_sha256']}|{EXPERIMENT_ID}"
    seed = sha(seed_basis.encode('utf-8'))

    # Metadata-only mandatory strata. Then deterministic seeded fill to 24.
    mandatory = set()
    mandatory |= {r['id'] for r in rows if is_boolean(r)}
    mandatory |= {r['id'] for r in rows if truth(r['Table'])}
    mandatory |= {r['id'] for r in rows if truth(r['Figure'])}
    mandatory |= {r['id'] for r in rows if truth(r['CrossPaper'])}
    mandatory |= {r['id'] for r in rows if truth(r['Math'])}
    if len(mandatory) > 24:
        raise ValueError('Metadata strata exceed the predeclared 24-question main cohort')
    rank = lambda qid: stable_rank(seed, qid)
    selected = set(mandatory)
    selected.update(sorted((qid for qid in residual_ids if qid not in selected), key=rank)[:24-len(selected)])
    ordered_ids = sorted(selected, key=rank)
    reserved = sorted(set(residual_ids) - selected, key=rank)
    selected_rows = [{**by_id[qid], 'selection_stratum': (
        'boolean' if is_boolean(by_id[qid]) else
        'table_or_figure' if truth(by_id[qid]['Table']) or truth(by_id[qid]['Figure']) else
        'multi_document' if truth(by_id[qid]['CrossPaper']) else
        'scope_or_math' if truth(by_id[qid]['Math']) or truth(by_id[qid]['Reconcile']) else
        'general')}
        for qid in ordered_ids]
    cohort_payload = [{k: r[k] for k in ('id', 'question', 'answer_unit')} for r in selected_rows]
    cohort_hash = sha(canonical(cohort_payload))
    residual_hash = sha(canonical(residual_ids))
    manifest = {
        'schema': 'full-development-option-c-cohort-v1',
        'experiment_id': EXPERIMENT_ID,
        'created_mode': 'offline_preparation_only',
        'authorized_label_columns_loaded': False,
        'source_question_file': 'data/raw/train_QA.csv',
        'source_columns_loaded': SOURCE_COLUMNS,
        'metadata_projection_sha256': sha(canonical([
            {k: str(getattr(row, k, '') or '') for k in SOURCE_COLUMNS}
            for row in frame.itertuples(index=False)
        ])),
        'eligibility_source': {
            'path': stage9_manifest_path.relative_to(ROOT).as_posix(),
            'sha256': sha(stage9_manifest_path.read_bytes()),
            'eligible_pool_sha256': stage9_manifest['eligible_pool_sha256'],
            'eligible_count_before_stage9_selection': len(eligible),
            'stage9_scored_ids': sorted(previously_scored),
            'stage9_scored_ids_sha256': sha(canonical(sorted(previously_scored))),
            'stage9_scored_count': len(previously_scored),
        },
        'exposure_subtraction': {
            'latest_run_manifest': multiarm_manifest_path.relative_to(ROOT).as_posix(),
            'latest_run_manifest_sha256': sha(multiarm_manifest_path.read_bytes()),
            'latest_run_ids': multiarm_manifest['question_ids'],
            'latest_run_count': len(latest_scored),
            'latest_run_ids_disjoint_from_stage9': not bool(previously_scored & latest_scored),
            'residual_ids_count': len(residual_ids),
            'residual_ids_sha256': residual_hash,
            'parent_24_manifest_sha256': sha(parent_manifest_path.read_bytes()),
            'parent_24_ids': parent_manifest['question_ids'],
            'parent_24_not_selected_count': len(set(parent_manifest['question_ids'])-latest_scored),
        },
        'selection': {
            'method': 'Include all eligible boolean, table-flagged, figure-flagged, cross-paper, and math-flagged questions; fill remaining slots by ascending SHA256(seed|question_id); final order by the same rank.',
            'seed_input': seed_basis,
            'seed_sha256': seed,
            'target_count': 24,
            'selected_question_ids': ordered_ids,
            'reserved_unselected_ids': reserved,
            'selected_stratum_counts': {s: sum(r['selection_stratum']==s for r in selected_rows)
                for s in ('boolean','table_or_figure','multi_document','scope_or_math','general')},
            'question_order': 'ascending SHA256(seed|question_id)',
            'selection_uses_answers_or_prior_predictions': False,
        },
        'question_set_sha256': cohort_hash,
        'questions': selected_rows,
        'labels_accessed': False,
        'protected_test_labels_accessed': False,
        'table_subcohort': {
            'selection_frozen_now': False,
            'rule': 'After shared planner outputs and local retrieval are frozen, classify all 24 using authenticated local PDFs/table metadata before any native answer request. Freeze up to six eligible IDs by the independent table seed; do not inspect answers or predictions.',
            'seed_sha256': sha(f'{seed}|table_opportunity_subset'.encode()),
            'max_questions': 6,
            'requires_pre_answer_local_source_audit': True,
        },
    }

    inventory = {
        'schema': 'full-development-inventory-v1',
        'generated_by': 'archive/repro/full_development_evaluation/prepare_offline.py',
        'mode': 'offline; metadata-only read; no provider calls; no answer-label access',
        'authorized_development_pool': {
            'path': 'data/raw/train_QA.csv', 'question_rows': int(len(frame)),
            'columns_loaded': SOURCE_COLUMNS,
            'answer_and_reference_columns_loaded': False,
        },
        'historical_sets': {
            'stage9_fresh_pool_before_stage9_sample': len(eligible),
            'stage9_paid_sample_scored': len(previously_scored),
            'latest_b_bd_bf_paid_sample_scored': len(latest_scored),
            'fresh_residual_after_those_two_sets': len(residual_ids),
            'frozen_main_cohort': 24,
            'reserved_unselected_from_residual': len(reserved),
            'locked_dev_manifest_selected_ids': len(locked.get('question_ids', [])),
            'locked_dev_manifest_sha256': sha(LOCKED.read_bytes()),
            'stage8f_native_holdout_declared_ids': 11,
            'stage8f_native_holdout_ids': ['q446','q016','q066','q407','q506','q440','q423','q467','q393','q504','q541'],
            'currently_unexposed_ids_from_that_declared_holdout': ['q504','q541'],
        },
        'classification_policy': {
            'EXPOSED_FOR_TUNING': 'Questions in diagnostic/forensic or answer-contract development cohorts; enumerate from run/manifests and exclude.',
            'SCORED_BUT_NOT_TUNED': 'Completed scored cohorts not used for targeted per-question tuning; still exposed and excluded from fresh estimates.',
            'FRESH_DEVELOPMENT': residual_ids,
            'RESERVED_BLIND': ['q504','q541'],
            'PROTECTED_TEST': {'path': 'data/raw/test_Q.csv', 'status': 'not opened; labels and test IDs not inspected'},
            'overlap_note': 'Historical category sets overlap; counts are not additive. The 64 IDs in LOCKED_DEV_EVAL_MANIFEST are not all currently blind: several overlap scored historical cohorts. Only q504/q541 of the separately declared 11-question Stage 8F holdout remain unexposed based on reviewed run IDs.'
        },
        'fresh_residual_ids_sha256': residual_hash,
        'frozen_cohort_sha256': cohort_hash,
    }

    table_rows = []
    selected_set = set(ordered_ids)
    for r in rows:
        table_flag, figure_flag = truth(r['Table']), truth(r['Figure'])
        if figure_flag and not table_flag:
            status = 'FIGURE_NOT_TABLE'
            next_step = 'Do not count as a table-adapter opportunity; evaluate only if prose/table retrieval independently qualifies.'
        elif table_flag:
            status = 'UNKNOWN'
            next_step = 'Question metadata signals a table; authenticate source/table and run actual adapter discovery after shared planner freeze.'
        else:
            status = 'UNKNOWN'
            next_step = 'No Table flag is not proof of no table; source-screen only if frozen retrieval/source metadata indicates a table opportunity.'
        table_rows.append({
            'question_id': r['id'], 'in_main_cohort': r['id'] in selected_set,
            'answer_unit_metadata': r['answer_unit'], 'table_flag': r['Table'],
            'figure_flag': r['Figure'], 'crosspaper_flag': r['CrossPaper'],
            'math_flag': r['Math'], 'reconcile_flag': r['Reconcile'],
            'preanswer_classification': status,
            'verified_table_candidate': 'NOT_CHECKED',
            'adapter_discovered': 'NOT_CHECKED',
            'verified_relation_exposed': 'NOT_CHECKED',
            'question_text_sha256': sha(r['question'].encode('utf-8')),
            'note': next_step,
        })
    return manifest, inventory, table_rows


def write_immutable(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        if path.read_bytes() != data:
            raise FileExistsError(f'Refusing to overwrite frozen artifact: {path}')
        return
    path.write_bytes(data)


def enrich_table_screen(rows: list[dict]) -> list[dict]:
    """Add the real-local, mock-original-query screen when its receipt exists."""
    run = OUT / 'offline_preflight_v1'
    receipt_path = run / 'LOCAL_NATIVE_PREFLIGHT.json'
    trace_path = run / 'RETRIEVAL_AND_SELECTION_TRACE.jsonl'
    if not receipt_path.is_file() or not trace_path.is_file():
        return rows
    receipt = json.loads(receipt_path.read_text(encoding='utf-8-sig'))
    traces = [json.loads(line) for line in trace_path.read_text(encoding='utf-8-sig').splitlines() if line.strip()]
    trace_by_id = {r['question_id']: r for r in traces}
    visible_by_id = {}
    for r in receipt.get('questions', []):
        if r.get('arm') == 'BF':
            visible_by_id[r['question_id']] = r.get('table_relations_visible', [])
    for row in rows:
        qid = row['question_id']; trace = trace_by_id.get(qid, {})
        audit = trace.get('table_candidate_audit', {})
        raw = audit.get('raw_table_candidates', [])
        structured = audit.get('structured_table_relations', [])
        visible = visible_by_id.get(qid, [])
        row.update({
            'offline_query_source': 'MOCK_ORIGINAL_QUESTION_OFFLINE_ONLY',
            'local_raw_table_candidate_count': len(raw),
            'local_table_ids': json.dumps([tid for item in raw for tid in item.get('table_ids', [])], separators=(',', ':')),
            'local_table_statuses': json.dumps([item.get('table_status') for item in structured], separators=(',', ':')),
            'local_verified_rows': sum(int(item.get('verified_partial_rows', 0)) for item in structured),
            'local_verified_visual_groups': sum(int(item.get('verified_visual_groups', 0)) for item in structured),
            'local_prompt_visible_relation_ids': json.dumps(visible, separators=(',', ':')),
            'local_BF_request_sha256': next((r.get('request_sha256') for r in receipt.get('questions', [])
                if r.get('question_id') == qid and r.get('arm') == 'BF'), ''),
        })
        if visible:
            row['preanswer_classification'] = 'VERIFIED_RELATIONS_EXPOSED'
            row['note'] = 'Verified table relations entered BF under the original-question local screen; repeat after real frozen planner queries before answer generation.'
        elif raw:
            row['preanswer_classification'] = 'TABLE_CANDIDATE_VERIFICATION_FAILED'
            row['verified_table_candidate'] = 'NO_VERIFIED_ROW_OR_VISUAL_GROUP'
            row['adapter_discovered'] = 'YES_MOCK_QUERY'
            row['verified_relation_exposed'] = 'NO_MOCK_QUERY'
            row['note'] = 'Candidate table(s) discovered, but no verified row/visual relation; mock original-question screen only, repeat with frozen planner.'
        elif truth(row['figure_flag']) and not truth(row['table_flag']):
            row['preanswer_classification'] = 'FIGURE_NOT_TABLE'
            row['adapter_discovered'] = 'NO_MOCK_QUERY'
            row['verified_relation_exposed'] = 'NO_MOCK_QUERY'
            row['note'] = 'Figure-only metadata; the table adapter is not a figure reader. Mock original-question screen found no table candidate.'
        else:
            row['preanswer_classification'] = 'UNKNOWN'
            row['adapter_discovered'] = 'NO_CANDIDATE_MOCK_QUERY'
            row['verified_relation_exposed'] = 'NO_MOCK_QUERY'
            row['note'] = 'No candidate in bounded original-question screen; this does not establish no table opportunity. Recheck with real frozen planner queries.'
    return rows


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument('--verify', action='store_true', help='verify existing frozen output bytes only')
    args = ap.parse_args()
    manifest, inventory, table_rows = build_freeze()
    table_rows = enrich_table_screen(table_rows)
    files = {
        OUT/'FRESH_COHORT_MANIFEST.json': (json.dumps(manifest, ensure_ascii=False, indent=2)+'\n').encode('utf-8'),
        OUT/'DATASET_INVENTORY.json': (json.dumps(inventory, ensure_ascii=False, indent=2)+'\n').encode('utf-8'),
    }
    import io
    stream = io.StringIO(newline='')
    writer = csv.DictWriter(stream, fieldnames=list(table_rows[0]), lineterminator='\n')
    writer.writeheader(); writer.writerows(table_rows)
    files[OUT/'TABLE_OPPORTUNITY_AUDIT.csv'] = stream.getvalue().encode('utf-8-sig')
    if args.verify:
        for path, expected in files.items():
            if not path.is_file() or path.read_bytes() != expected:
                raise SystemExit(f'FROZEN_OUTPUT_MISMATCH: {path.relative_to(ROOT)}')
        print('OFFLINE_FREEZE_VERIFIED', manifest['question_set_sha256'], len(manifest['selection']['selected_question_ids']))
    else:
        for path, data in files.items():
            if path.name == 'TABLE_OPPORTUNITY_AUDIT.csv' and path.exists() and path.read_bytes() != data:
                backup = OUT / 'TABLE_OPPORTUNITY_AUDIT_METADATA_ONLY.csv'
                write_immutable(backup, path.read_bytes())
                path.write_bytes(data)
            else:
                write_immutable(path, data)
        print('OFFLINE_FREEZE_CREATED', manifest['question_set_sha256'], len(manifest['selection']['selected_question_ids']))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
