"""One resumable inference path for development and competition submission."""
from dataclasses import asdict
from pathlib import Path
import csv
import json
import os

from wattbot.storage import run_lock, save
from wattbot.common import digest, file_hash, write_csv
from wattbot.native.benchmark import load_inputs
from wattbot.contracts import ContractError, Question, SubmissionAnswer
from wattbot.corpus.store import Corpus
from wattbot.generation.reservations import BudgetSpec, BudgetedOpenRouter, verify_pricing
from wattbot.native.vertical_slice import WattBot
from wattbot.retrieval.hybrid import HybridSearch, load_budget

SCORER_SHA = '73f3099ae1e680f71abddc5be8a6fd462c693ad021289acf3022f261c7edd5c4'


def sources(root):
    paths = list((root / 'wattbot').glob('*.py'))
    paths += [root / p for p in ('Score.py', 'indexes/bm25/manifest.json',
                                'indexes/phase2/bge/manifest.json')]
    return {p.relative_to(root).as_posix(): file_hash(p) for p in sorted(paths)}


def run_inputs(root, benchmark, task):
    if task == 'development':
        return load_inputs(root, benchmark)
    if task != 'submission':
        raise ContractError('Unknown task')
    with (root / 'data/raw/test_Q.csv').open(encoding='utf-8-sig', newline='') as f:
        reader = csv.DictReader(f)
        fields = ('id', 'question', 'answer_unit')
        if not set(fields) <= set(reader.fieldnames or []):
            raise ContractError('Submission input is missing required question fields')
        # Official test CSV includes empty answer-related columns. Project only
        # these three permitted inputs; never pass label fields to inference.
        questions = [Question.from_dict({k: r[k] for k in fields}) for r in reader]
    if len(questions) != 317 or len({q.id for q in questions}) != 317:
        raise ContractError('Competition submission requires exactly 317 unique questions')
    return questions


def export(out, ids, config_hash):
    predictions = []
    for qid in ids:
        path = out / 'questions' / (qid + '.json')
        if not path.exists():
            raise ContractError('Incomplete run; no submission exported')
        r = json.loads(path.read_text(encoding='utf-8'))
        if r.get('configuration_digest') != config_hash or r.get('status') not in {'answer', 'abstain'}:
            raise ContractError('Execution errors cannot become abstentions or disappear from denominator')
        if r.get('id') != qid or r['submission'].get('id') != qid:
            raise ContractError('Checkpoint/submission ID mismatch')
        predictions.append(asdict(SubmissionAnswer(**r['submission'])))
    if len(set(ids)) != len(ids):
        raise ContractError('Duplicate export IDs')
    target = out / 'submission.csv'
    if target.exists():
        with target.open(encoding='utf-8', newline='') as handle:
            if list(csv.DictReader(handle)) != predictions:
                raise ContractError('Existing submission differs; preserve it and investigate')
    else:
        write_csv(target, predictions)
    return predictions


def run(root: Path, benchmark: Path, out: Path, spec: BudgetSpec, *,
        approved_dollars: str, total_calls=48, task='development',
        mode='hybrid-rerank', tokens=10000, resume=False):
    spec.validate()
    from decimal import Decimal
    if Decimal(approved_dollars) != Decimal(spec.maximum_dollars):
        raise ContractError('Explicit spending approval must equal the configured dollar cap')
    if total_calls != spec.maximum_requests + 1:
        raise ContractError('Total API call cap must reserve one catalog call')
    if not os.environ.get('OPENROUTER_API_KEY', '').strip():
        raise ContractError('OPENROUTER_API_KEY missing from this process environment; set $env:OPENROUTER_API_KEY in this PowerShell session')
    questions = run_inputs(root, benchmark, task)
    if any(not q.id or Path(q.id).name != q.id or '/' in q.id or '\\' in q.id or ':' in q.id for q in questions):
        raise ContractError('Unsafe question ID')
    if file_hash(root / 'Score.py') != SCORER_SHA:
        raise ContractError('Official scorer changed')
    cfg = {'schema': 2, 'task': task, 'inputs_digest': digest([asdict(q) for q in questions]),
           'question_ids': [q.id for q in questions], 'sources': sources(root),
           'budget': json.loads(json.dumps(asdict(spec))), 'total_api_call_limit': total_calls,
           'retrieval_mode': mode, 'evidence_tokens': tokens, 'temperature': 0,
           'recovery_rounds': 1, 'pdf_native_recovery': True, 'pdf_vision': False}
    cfg['configuration_digest'] = digest(cfg)
    if not resume:
        out.mkdir(parents=True, exist_ok=False)
    elif not out.is_dir():
        raise ContractError('Missing resume directory')
    with run_lock(out):
        config_path = out / 'configuration.json'
        if resume:
            if not config_path.exists() or json.loads(config_path.read_text(encoding='utf-8')) != cfg:
                raise ContractError('Resume configuration/source/input mismatch')
        else:
            save(config_path, cfg)
        corpus, search = Corpus.load(root), HybridSearch(root, mode)
        budget = load_budget(root, tokens)
        pricing_path = out / 'pricing' / 'pricing_receipt.json'
        if resume:
            if not pricing_path.exists():
                raise ContractError('Missing pricing receipt; reconcile setup without retrying catalog')
            pricing = json.loads(pricing_path.read_text(encoding='utf-8'))
        else:
            pricing = verify_pricing(spec, out / 'pricing', total_calls=total_calls)
        if (pricing.get('verified') is not True or pricing.get('model') != spec.model or
            pricing.get('input_ceiling') != spec.input_dollars_per_million_ceiling or
            pricing.get('output_ceiling') != spec.output_dollars_per_million_ceiling or
            pricing.get('catalog_api_calls') != 1):
            raise ContractError('Mismatched verified pricing receipt')
        client = BudgetedOpenRouter(out, spec, approved_digest=digest(asdict(spec)),
            pricing_verified=True, model_context_limit=pricing['context_limit'])
        engine = WattBot(corpus, search, budget, client, page_recovery=True, media_output=out / 'media')
        (out / 'questions').mkdir(exist_ok=True)
        for i, q in enumerate(questions, 1):
            path = out / 'questions' / (q.id + '.json')
            if path.exists():
                old = json.loads(path.read_text(encoding='utf-8'))
                if (old.get('configuration_digest') != cfg['configuration_digest'] or
                    old.get('id') != q.id or old.get('status') not in {'answer', 'abstain'}):
                    raise ContractError('Saved failure or checkpoint mismatch; manual investigation required')
                SubmissionAnswer(**old['submission'])
                continue
            client.current_id = q.id
            if any(e['question_id'] == q.id for e in client.entries):
                raise ContractError('Prior request without question checkpoint; reconcile manually')
            try:
                result = engine.answer(q)
            except Exception as error:
                key = os.environ.get('OPENROUTER_API_KEY', '')
                save(path, {'id': q.id, 'status': 'execution_error', 'error_type': type(error).__name__,
                            'error': str(error).replace(key, '[REDACTED]') if key else str(error),
                            'configuration_digest': cfg['configuration_digest']})
                raise
            result['configuration_digest'] = cfg['configuration_digest']
            save(path, result)
            print(f'[{i}/{len(questions)}] {q.id}: {result["status"]}', flush=True)
        export(out, cfg['question_ids'], cfg['configuration_digest'])
        return {'questions': len(questions), 'submission': str(out / 'submission.csv'),
                'api_calls': len(client.entries) + 1,
                'actual_cost_dollars': str(sum((Decimal(e['actual_cost']) for e in client.entries), Decimal(0)))}
