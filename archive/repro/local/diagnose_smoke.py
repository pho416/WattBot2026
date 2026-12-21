"""Offline inspection/replay of recorded scientific responses. No network APIs."""
from dataclasses import asdict
import csv
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from wattbot.generation.api_budget import validate_replay_response
from wattbot.common import file_hash
from wattbot.contracts import Question
from wattbot.grounding.scientific import evaluate_proof

OUT = ROOT / 'outputs/research/semantic_evidence_program/step6/diagnosis_20261118'
ALLOCATION = ROOT / 'outputs/research/backbone_api_budget/allocations/canonical_3cf31efcf743a61504b9'


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    ledger = json.loads((ALLOCATION / 'global_budget.json').read_text())
    results = []
    for entry in ledger['entries']:
        if entry['question_id'] not in {'q222', 'q243'}:
            continue
        n = entry['number']
        request_path, response_path = [ALLOCATION / (kind + f'-{n:04d}.json') for kind in ('request', 'response')]
        request, response = [json.loads(p.read_text()) for p in (request_path, response_path)]
        validate_replay_response(entry, response)
        if not entry['candidate'].endswith('scientific'):
            continue
        prompt = json.loads(request['messages'][-1]['content'])
        raw = json.loads(response['choices'][0]['message']['content'])
        question = Question.from_dict(prompt['question'])
        # Actual status branch returns before any source/numeric/operand access.
        result = evaluate_proof(raw, question, [])
        assert raw['status'] == 'insufficient' and result is None
        item = {'request_number': n, 'id': question.id, 'question': asdict(question), 'raw_response': raw,
                'offline_proof_result': result, 'operand_verifier_invoked': False,
                'request_sha256': file_hash(request_path), 'response_sha256': file_hash(response_path),
                'original_sources': prompt['original_sources'], 'prompt_keys': list(prompt),
                'request_replay_validated': True, 'new_provider_calls': 0}
        results.append(item)
        (OUT / f'prompt_{n:04d}.json').write_text(json.dumps(prompt, indent=2), encoding='utf-8')
        snippets = []
        for source in prompt['original_sources']:
            lines = source['lines']
            selected = set()
            for index, line in enumerate(lines):
                text = line['text'].casefold()
                if any(term in text for term in ('gemma', 'bloom', 'benchmark', 'cloud', 'parameters', '50.5', '1247', 'carbon footprint')):
                    selected.update(range(max(0, index - 2), min(len(lines), index + 4)))
            if selected:
                snippets.append({'evidence_id': source['id'], 'doc_id': source['doc_id'], 'page': source['page'],
                                 'source_kind': source['source_kind'], 'lines': [lines[i] for i in sorted(selected)],
                                 'table': source.get('table')})
        (OUT / f'focused_sources_{n:04d}.json').write_text(json.dumps(snippets, indent=2), encoding='utf-8')
        print(json.dumps({'request': n, 'question': asdict(question), 'raw': raw, 'source_count': len(prompt['original_sources'])}, indent=2))
    refs = []
    with (ROOT / 'data/raw/train_QA.csv').open(encoding='utf-8-sig', newline='') as stream:
        for row in csv.DictReader(stream):
            if row['id'] in {'q222', 'q243'}:
                refs.append(row)
    (OUT / 'PERMITTED_DEVELOPMENT_REFERENCES.json').write_text(json.dumps(refs, indent=2), encoding='utf-8')
    (OUT / 'OFFLINE_RESPONSE_REPLAY.json').write_text(json.dumps(results, indent=2), encoding='utf-8')
    print(json.dumps(refs, indent=2))


if __name__ == '__main__':
    main()
