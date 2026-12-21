"""Offline replay of frozen native response parsing and lossless serialization."""
from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from wattbot.submission.serialization import serialize_explicit_boolean_answer
from wattbot.contracts import Question


OUT = ROOT / 'outputs/research/stage9_answer_contract_repair/ARCHIVED_RESPONSE_REPLAY.json'
CASES = (
    ('native_ab_a_vs_d/run_20261121T202047Z_final_b78a5c5b', 'q446_A_native'),
    ('native_ab_a_vs_d/run_20261121T202047Z_final_b78a5c5b', 'q440_A_native'),
    ('native_ab_a_vs_d/run_20261121T202047Z_final_b78a5c5b', 'q506_D_P'),
    ('native_multiarm_fresh_cohort/run_20261121T211524Z_multiarm_9539c7dc', 'q289_E_P'),
    ('native_multiarm_fresh_cohort/run_20261121T211524Z_multiarm_9539c7dc', 'q289_G_P'),
    ('native_multiarm_fresh_cohort/run_20261121T211524Z_multiarm_9539c7dc', 'q460_E_P'),
    ('native_multiarm_fresh_cohort/run_20261121T211524Z_multiarm_9539c7dc', 'q460_G_P'),
    ('native_multiarm_fresh_cohort/run_20261121T211524Z_multiarm_9539c7dc', 'q355_A_native'),
    ('native_multiarm_fresh_cohort/run_20261121T211524Z_multiarm_9539c7dc', 'q469_A_native'),
    ('native_multiarm_fresh_cohort/run_20261121T211524Z_multiarm_9539c7dc', 'q469_E_P'),
    ('native_ab_a_vs_d/run_20261121T202047Z_final_b78a5c5b', 'q393_A_native'),
)


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def main() -> int:
    records = []
    for run, prediction_name in CASES:
        path = ROOT / 'outputs/research' / run / 'predictions' / (prediction_name + '.json')
        content = path.read_bytes()
        wrapped = json.loads(content)
        prediction = wrapped.get('prediction', wrapped)
        raw_response = prediction.get('raw_response')
        if not isinstance(raw_response, str):
            raise RuntimeError(f'{prediction_name}: archived raw_response missing')
        raw = json.loads(raw_response)
        native = prediction.get('native_answer')
        submission = prediction.get('submission')
        if not isinstance(native, dict) or not isinstance(submission, dict):
            raise RuntimeError(f'{prediction_name}: parsed/native submission missing')
        if raw.get('answer_value') != native.get('answer_value'):
            raise RuntimeError(f'{prediction_name}: raw/parsed answer_value mismatch')
        prompt = prediction.get('prompt', '')
        match = re.search(r'\nQuestion:\s*(.*?)\n\nContext:', prompt, re.S)
        if not match:
            raise RuntimeError(f'{prediction_name}: frozen prompt question not recoverable')
        question_text = match.group(1).strip()
        question = Question(prediction['id'], question_text, submission['answer_unit'])
        normalized = serialize_explicit_boolean_answer(question, prediction,
            allow_embedded_boolean_type=True)
        final = normalized['submission']
        for field in ('id', 'answer_unit', 'ref_id', 'explanation'):
            if final.get(field) != submission.get(field):
                raise RuntimeError(f'{prediction_name}: serializer changed {field}')
        records.append({
            'prediction_file': str(path.relative_to(ROOT)).replace('\\', '/'),
            'prediction_file_sha256': sha256(content),
            'raw_response_sha256': sha256(raw_response.encode('utf-8')),
            'question_id': prediction['id'],
            'arm': prediction_name.split('_', 1)[1],
            'question_sha256': sha256(question_text.encode('utf-8')),
            'raw_answer_value': raw.get('answer_value'),
            'parsed_answer_value': native.get('answer_value'),
            'native_answer_text': native.get('answer'),
            'archived_submission_answer_value': submission.get('answer_value'),
            'replayed_submission_answer_value': final.get('answer_value'),
            'answer_unit': submission.get('answer_unit'),
            'raw_citations': raw.get('ref_id'),
            'archived_citations': submission.get('ref_id'),
            'replayed_citations': final.get('ref_id'),
            'explanation': submission.get('explanation'),
            'replayed_explanation': final.get('explanation'),
            'explanation_sha256': sha256(str(submission.get('explanation', '')).encode('utf-8')),
            'normalization_applied': normalized is not prediction,
            'normalization_metadata': normalized.get('lossless_task_serialization', []),
        })
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({'schema': 1, 'offline_only': True, 'records': records},
                              indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    print(json.dumps({'records': len(records), 'output': str(OUT),
                      'normalized': sum(r['normalization_applied'] for r in records)}, indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
