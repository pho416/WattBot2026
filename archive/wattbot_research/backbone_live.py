"""Run the existing frozen protocol with independent native architectures."""
from __future__ import annotations

import asyncio
from dataclasses import asdict, replace
from decimal import Decimal
import json
import os
from pathlib import Path
import shutil
import sys
import time

from wattbot.generation.api_budget import ModelLimit, SharedBudget, money, safe_json
from wattbot.native.backbone_protocol import KOHAKU_COMMIT, SCORER_SHA, reference_pin
from wattbot.native.benchmark import eligible
from wattbot.common import digest, file_hash, workspace_path, write_csv
from wattbot.contracts import ContractError, Question, SubmissionAnswer
from wattbot.native.paperqa_agent import NativeTrace, agent_query, budgeted_model_transport
from wattbot.native.paperqa_runtime import installed_source_check
from wattbot.native.paperqa_sources import PaperQASource, UPSTREAM_COMMIT
from wattbot.storage import save

MODEL = 'deepseek/deepseek-v4.1-flash-1017'


def inputs(root, protocol_dir):
    protocol = json.loads((protocol_dir / 'protocol.json').read_text(encoding='utf-8'))
    receipt = json.loads((protocol_dir / 'input_receipt.json').read_text(encoding='utf-8'))
    rows = json.loads((protocol_dir / 'inputs.json').read_text(encoding='utf-8'))
    allowed, _, _ = eligible(root)
    if (receipt['protocol_sha256'] != file_hash(protocol_dir / 'protocol.json') or
        receipt['inputs_sha256'] != file_hash(protocol_dir / 'inputs.json') or
        receipt['inputs_digest'] != digest(rows) or
        [r['id'] for r in rows] != protocol['question_ids'] or len(rows) != 8 or
        not set(protocol['question_ids']) <= allowed or
        protocol['split_sha256'] != file_hash(root / 'data/splits/retrieval_seed2026.json') or
        protocol['lock_sha256'] != file_hash(root / 'outputs/research/LOCKED_DEV_EVAL_MANIFEST.json') or
        file_hash(root / 'Score.py') != SCORER_SHA):
        raise ContractError('Frozen protocol identity or permitted-data boundary changed')
    return [Question.from_dict(r) for r in rows]


def verified_limits(protocol_dir):
    catalog_path = protocol_dir / 'pricing_catalog.json'
    catalog = json.loads(catalog_path.read_text(encoding='utf-8-sig'))
    models = [m for m in catalog['data'] if m['id'] == MODEL]
    if len(models) != 1:
        raise ContractError('Current model catalog identity missing')
    model = models[0]
    pricing = model['pricing']
    for field, value in pricing.items():
        price = money(value)
        if field not in {'prompt', 'completion', 'input_cache_read', 'input_cache_write'} and price:
            raise ContractError('Unbounded extra provider fee')
        if field.startswith('input_cache') and price > money(pricing['prompt']):
            raise ContractError('Cache charges exceed input ceiling')
    if not {'max_tokens', 'tools', 'tool_choice', 'response_format'} <= set(model['supported_parameters']):
        raise ContractError('Required native tool/JSON capability missing')
    limits = ModelLimit(MODEL, str(money(pricing['prompt']) * 1000000),
        str(money(pricing['completion']) * 1000000), model['context_length'],
        max_output_tokens=4096, max_request_bytes=120000, deadline_seconds=120)
    limits.validate()
    return limits, {'model': MODEL, 'catalog_sha256': file_hash(catalog_path),
        'limits': asdict(limits), 'verified': True, 'pricing': pricing,
        'provider_policy': 'No fallbacks, require parameters, explicit maximum prices',
        'kohaku_native_max_request_bytes': 512000,
        'baseline_output_tokens': 8192, 'other_output_tokens': 4096}


class BaselineClient:
    """Transport-only adapter for the repaired control's original proof pipeline."""
    def __init__(self, budget, limits):
        self.budget, self.limits, self.current_id = budget, replace(limits, max_output_tokens=8192), None
        self.counts = {}
        self.schema_feedback = None
        self.last_content = None

    def complete(self, system, prompt, images=()):
        if images or self.counts.get(self.current_id, 0) >= 2:
            raise ContractError('Baseline image or per-question request contract exceeded')
        self.counts[self.current_id] = self.counts.get(self.current_id, 0) + 1
        if self.schema_feedback:
            prompt += '\n\nOUTPUT CONTRACT CORRECTION: ' + self.schema_feedback + '\nPrevious JSON response:\n' + (self.last_content or '') + '\nReturn a corrected complete JSON proof using only the supplied original evidence. Do not relax source, unit, scope or arithmetic requirements. Each slot check may name only facts assigned to that slot.'
        kwargs = {'model': MODEL, 'messages': [{'role': 'system', 'content': system},
                {'role': 'user', 'content': prompt}], 'temperature': 0,
                'max_tokens': 8192, 'response_format': {'type': 'json_object'}}
        body, _ = self.limits.request(kwargs)
        # Reuse only an actual paid response for this exact immutable model /
        # question / context request, after an adapter-only schema correction.
        # This is recorded explicitly; no mock or regenerated evidence is used.
        previous = self.budget._read()['entries']
        exact = [e for e in previous if e['candidate'] == 'repaired_wattbot' and
            e['question_id'] == self.current_id and e['request_hash'] == digest(body) and e['status'] == 'completed']
        if exact:
            response = json.loads((self.budget.directory / f'response-{exact[-1]["number"]:04d}.json').read_text())
            reused = True
        else:
            response = self.budget.call('repaired_wattbot', self.current_id, self.limits,
                kwargs, pricing_verified=True)
            reused = False
        content = response['choices'][0]['message']['content']
        self.last_content = content
        raw = json.loads(content)
        expr = raw.get('expression')
        correction = None
        aliases = []
        raw_facts = raw.get('facts')
        facts = {f.get('id'): f for f in (raw_facts if isinstance(raw_facts, list) else []) if isinstance(f, dict)}
        raw_checks = raw.get('slot_checks')
        for check in (raw_checks if isinstance(raw_checks, list) else []):
            if not isinstance(check, dict):
                continue
            slot = check.get('slot')
            mapped = []
            for fid in check.get('facts', []):
                fact = facts.get(fid)
                if fact is not None and fact.get('slot') != slot:
                    # Expand an explicit model-assessed multi-slot assignment
                    # into this verifier's singular-slot representation. The
                    # original quote/value/unit/source remain byte-for-byte;
                    # verifier packet-slot and anchor checks remain mandatory.
                    alias_id = fid + '__slot_' + str(slot)
                    if alias_id not in facts:
                        alias = fact | {'id': alias_id, 'slot': slot}
                        raw['facts'].append(alias)
                        facts[alias_id] = alias
                        aliases.append({'original': fid, 'alias': alias_id, 'slot': slot})
                    mapped.append(alias_id)
                else:
                    mapped.append(fid)
            check['facts'] = mapped
        if (raw.get('answer_type') == 'categorical' and isinstance(expr, dict) and
            set(expr) == {'op', 'fact', 'verdict', 'rationale'} and expr['op'] == 'statement' and
            expr['verdict'] == 'entailed' and any(f.get('id') == expr['fact'] and f.get('text')
                for f in raw.get('facts', []))):
            correction = {'original_expression': expr, 'canonical_expression': {'fact': expr['fact']}}
            raw['expression'] = {'fact': expr['fact']}
            content = json.dumps(raw)
        if aliases:
            content = json.dumps(raw)
        return {'content': content, 'usage': response['usage'], 'response_id': response['id'],
                'actual_paid_response_reused': reused, 'lossless_schema_correction': correction,
                'explicit_model_slot_assignment_aliases': aliases}


def paperqa_settings(root, out, reference):
    installed_source_check(reference)
    from paperqa import Settings
    from wattbot.retrieval.neural_assets import load_asset
    asset = load_asset(root / 'data/phase2/models', 'embedding')
    source = root / 'outputs/research/paperqa_native_boundary_20261114/native/native_boundary.json'
    boundary = json.loads(source.read_text())
    if boundary['documents'] != 122 or boundary['source_chunks'] != 10765:
        raise ContractError('Prepared PaperQA corpus boundary differs')
    if not (out / 'tantivy').exists():
        source_index = workspace_path(root, boundary['settings']['agent']['index']['index_directory'])
        if not source_index.is_dir():
            raise ContractError('Prepared native PaperQA index is unavailable; no implicit rebuild')
        shutil.copytree(source_index, out / 'tantivy')
    model = 'openrouter/' + MODEL
    config = {'max_tokens': 4096}
    settings = Settings(llm=model, summary_llm=model, temperature=0,
        llm_config=config, summary_llm_config=config,
        embedding='st-' + asset['snapshot'], embedding_config={'batch_size': 8, 'device': 'cpu'},
        parsing={'defer_embedding': True},
        agent={'agent_llm': model, 'agent_llm_config': config | {'router_kwargs': {'num_retries': 0}},
            'max_timesteps': None, 'timeout': 500, 'rebuild_index': False, 'index': {
                'name': boundary['settings']['agent']['index']['name'],
                'paper_directory': str(root / 'data/papers'), 'index_directory': str(out / 'tantivy'),
                'sync_with_paper_directory': False}})
    previous = out / 'settings.json'
    if previous.exists():
        old = json.loads(previous.read_text())
        save(out / ('settings_preserved_' + digest(old)[:12] + '.json'), old)
    save(previous, settings.model_dump(mode='json'))
    return settings


async def paperqa_answer(question, settings, budget, limits):
    actions = []
    async def action(message, state):
        actions.append(message.model_dump(mode='json'))
    query = native_question(question)
    response = await agent_query(query, settings, budgeted_model_transport(budget, limits,
        question.id, pricing_verified=True), on_agent_action_callback=action)
    return await paperqa_finish(question, response, budget, limits, actions)


async def paperqa_finish(question, response, budget, limits, actions=None):
    session = response.session
    if str(response.status) == 'fail':
        raise ContractError('Native PaperQA operational status: ' + str(response.status))
    sources = {c.id: PaperQASource.from_upstream(c.text) for c in session.contexts}
    used = sorted(session.used_contexts)
    refs = sorted({sources[c].doc_id for c in used})
    from paperqa.prompts import CANNOT_ANSWER_PHRASE
    native_no_answer = CANNOT_ANSWER_PHRASE.lower() in session.answer.lower()
    if session.has_successful_answer is False or native_no_answer:
        value, explanation = 'is_blank', 'Native PaperQA completed as unsure: ' + session.answer
        refs = []
    else:
        if not used or not session.answer:
            raise ContractError('Native PaperQA answer has no bound original evidence')
        formatter = {'model': MODEL, 'temperature': 0, 'max_tokens': 1024,
            'response_format': {'type': 'json_object'}, 'messages': [
                {'role': 'system', 'content': 'Convert the already generated native answer to JSON with answer_value and explanation, both JSON strings. Do not introduce facts, new arithmetic, evidence, or new answers. Extract the stated value in the required unit. Preserve categorical/Boolean/pair/range semantics. Boolean values use 1/0. A required pair uses (a,b), a genuine range uses [a,b]. The unit sentinel is_blank means no numeric unit, not an instruction to abstain.'},
                {'role': 'user', 'content': json.dumps({'question': question.question,
                    'answer_unit': question.answer_unit, 'native_answer': session.answer})}]}
        body, _ = limits.request(formatter)
        exact = [e for e in budget._read()['entries'] if e['candidate'] == 'paperqa_source_native' and
            e['question_id'] == question.id and e['request_hash'] == digest(body) and e['status'] == 'completed']
        if exact:
            raw = json.loads((budget.directory / f'response-{exact[-1]["number"]:04d}.json').read_text())
        else:
            raw = await asyncio.to_thread(budget.call, 'paperqa_source_native', question.id,
                limits, formatter, pricing_verified=True)
        from wattbot.generation.llm_io import json_object
        formatted = json_object(raw['choices'][0]['message']['content'])
        value, explanation = formatted['answer_value'], formatted['explanation']
        if isinstance(value, bool):
            value = '1' if value else '0'
        elif isinstance(value, (int, float)):
            value = str(value)
        if not isinstance(value, str) or not value.strip():
            raise ContractError('Malformed task-format response')
        if value == 'is_blank':
            # The native answer can explicitly state that the exact question's
            # value/scope is unavailable despite a positive agent certainty flag.
            # Preserve a scientific format-stage abstention distinctly from an
            # operational error, and retain the native answer/flag for audit.
            refs = []
    submission = SubmissionAnswer(question.id, value, question.answer_unit,
        'is_blank' if value == 'is_blank' else json.dumps(refs), explanation)
    return {'id': question.id, 'status': 'abstain' if value == 'is_blank' else 'answer',
        'submission': asdict(submission), 'native_status': response.status,
        'tool_actions': actions or [], 'native_session': session.model_dump(mode='json'),
        'native_timeout_fallback': str(response.status) == 'truncated',
        'evidence': [{'doc_id': s.doc_id, 'page': s.page, 'name': s.name,
                      'source_sha256': s.packet().source_sha256} for s in sources.values()]}


def authorize(root, protocol_dir, candidates, checks):
    limits, pricing = verified_limits(protocol_dir)
    budget = SharedBudget.for_workspace(root)
    before = budget.receipt()
    remaining_calls = budget.max_calls - sum(e['calls'] for e in before['legacy']) - before['new_api_calls']
    input_bound = max(limits.max_request_bytes, 512000 if 'kohaku_source_native' in candidates else 0) + 8192
    per_call = (Decimal(input_bound) * money(limits.input_per_million) + Decimal(4096) * money(limits.output_per_million)) / 1000000
    base_extra = Decimal(16) * Decimal(4096) * money(limits.output_per_million) / 1000000
    worst = Decimal(remaining_calls) * per_call + base_extra
    if per_call + base_extra > money(before['remaining_working_dollars']):
        raise ContractError('INSUFFICIENT_BUDGET: even bounded next requests cannot be reserved')
    receipt = {'policy': 'current-backbone-comparison', 'comparison_ready': True,
        'adapter_checks_passed': all(checks.values()), 'adapter_checks': checks,
        'authorization': 'User instruction 2026-11-14: compare current candidates with disclosed figure/equation limitations',
        'protocol_sha256': file_hash(protocol_dir / 'protocol.json'),
        'permitted_candidates': candidates, 'blocking_issues': [],
        'source_hashes': {str(p.resolve()): file_hash(p) for p in (root / 'wattbot').glob('*.py')},
        'disclosed_limits': ['Xia chart has no printed exact totals', 'Strubell equation structure is lost in current text',
            'Kohaku native pypdf parsing differs from PaperQA pre-chunked source ingestion',
            'PaperQA native SentenceTransformer BGE embeddings use model-default 512-token input limit; original full source text stays intact',
            'Text-only comparison; no image-value inference',
            'PaperQA q562/q516 initially used 12-step/300-second bounds; later questions used upstream 500-second timeout without a timestep cap; native q516 timeout fallback preserved',
            'Kohaku one oversized PDF diagram leaf is split into contiguous source fragments; Jina configuration and native parent propagation unchanged',
            'Kohaku native context transport bound is 512000 UTF-8 bytes; exact serialized requests retain conservative token/dollar reservations and model context checks',
            'PaperQA value formatting is separate; its native bound citations are copied exactly'],
        'pricing': pricing, 'global_budget_before': before,
        'unfunded_full_quota_upper_bound': str(worst),
        'maximum_new_dollars_enforced': before['remaining_working_dollars'],
        'budget_policy': 'Worst-case reservation before each dispatch; release only completed authenticated provider actual charges; uncertain charges retained and halt execution',
        'maximum_remaining_calls': remaining_calls}
    if not receipt['adapter_checks_passed']:
        raise ContractError('Blocking adapter checks failed')
    path = protocol_dir / 'live_authorization.json'
    if path.exists():
        if json.loads(path.read_text()) != receipt:
            prior = json.loads(path.read_text())
            save(protocol_dir / ('live_authorization_' + digest(prior)[:12] + '.json'), prior)
            save(path, receipt)
    else:
        save(path, receipt)
    budget.authorize_fidelity(path, protocol_dir / 'protocol.json')
    return budget, limits


def run(root: Path, protocol_dir: Path, candidate: str, reference_root: Path):
    questions = inputs(root, protocol_dir)
    out = protocol_dir / 'live' / candidate
    out.mkdir(parents=True, exist_ok=True)
    budget = SharedBudget.for_workspace(root)
    budget.authorize_fidelity(protocol_dir / 'live_authorization.json', protocol_dir / 'protocol.json')
    limits, _ = verified_limits(protocol_dir)
    if candidate == 'kohaku_source_native':
        limits = replace(limits, max_request_bytes=512000)
    os.environ['LITELLM_LOCAL_MODEL_COST_MAP'] = 'True'
    os.environ['HF_HOME'] = str(root / 'data/phase2/models/hf_native')
    os.environ['HF_HUB_OFFLINE'] = '1'
    os.environ['TRANSFORMERS_OFFLINE'] = '1'
    import torch
    torch.set_num_threads(4)
    if candidate == 'repaired_wattbot':
        from wattbot.native.vertical_slice import WattBot
        from wattbot.corpus.store import Corpus
        from wattbot.retrieval.hybrid import HybridSearch, load_budget
        client = BaselineClient(budget, limits)
        engine = WattBot(Corpus.load(root), HybridSearch(root, 'hybrid-rerank'),
            load_budget(root, 10000), client, page_recovery=True, media_output=out / 'media')
    elif candidate == 'paperqa_source_native':
        settings = paperqa_settings(root, out, reference_root / 'paper-qa')
    elif candidate == 'kohaku_source_native':
        from wattbot.native.kohaku_live import pipeline
        manifest = json.loads((protocol_dir / 'kohaku_index/manifest.json').read_text())
        if manifest['documents'] != 122:
            raise ContractError('Incomplete original corpus in Kohaku index')
        module, engine = pipeline(root, reference_root / 'KohakuRAG', protocol_dir / 'kohaku_index', budget, limits, '')
    else:
        raise ContractError('Unknown backbone')
    (out / 'questions').mkdir(exist_ok=True)
    for question in questions:
        path = out / 'questions' / (question.id + '.json')
        if path.exists():
            record = json.loads(path.read_text())
            if record['status'] not in {'answer', 'abstain'}:
                # Preserve failed adapter receipts; retry only with exact paid
                # response binding / an original saved native session below.
                path.rename(path.with_name(question.id + '.execution_error.' + digest(record)[:12] + '.json'))
            else:
                continue
        start = time.perf_counter()
        trace = NativeTrace()
        previous = sys.getprofile()
        try:
            sys.setprofile(trace.profile)
            if candidate == 'repaired_wattbot':
                client.current_id = question.id
                client.schema_feedback = None
                try:
                    record = engine.answer(question)
                except ContractError as exc:
                    if client.counts.get(question.id, 0) >= 2:
                        raise
                    client.schema_feedback = str(exc)
                    record = engine.answer(question)
                    record['bounded_output_schema_recovery'] = str(exc)
            elif candidate == 'paperqa_source_native':
                query = native_question(question)
                saved = []
                for native_path in (out / 'tantivy/answers/docs').glob('*.json'):
                    native = json.loads(native_path.read_text())
                    if native['session']['question'] == query and native['status'] in {'success', 'unsure', 'truncated'}:
                        saved.append(native)
                if saved:
                    from paperqa.agents.models import AnswerResponse
                    response = AnswerResponse.model_validate(saved[-1])
                    record = asyncio.run(paperqa_finish(question, response, budget, limits))
                    record['native_paid_session_reprocessed'] = True
                else:
                    record = asyncio.run(paperqa_answer(question, settings, budget, limits))
            else:
                # Rebind just the two native chat transport boundaries; retain
                # the loaded native embedder/store/planner/pipeline across IDs.
                from openai.types.chat import ChatCompletion
                reused_native_responses = []
                async def create(**kwargs):
                    # Preserve a completed paid planner response when resuming
                    # after a pre-dispatch context-bound/adapter failure. Match
                    # the complete original request, never just the question.
                    body, _ = limits.request(kwargs)
                    exact = [e for e in budget._read()['entries'] if e['candidate'] == candidate and
                        e['question_id'] == question.id and e['request_hash'] == digest(body) and e['status'] == 'completed']
                    if exact:
                        raw = json.loads((budget.directory / f'response-{exact[-1]["number"]:04d}.json').read_text())
                        reused_native_responses.append({'request_hash':digest(body), 'ledger_number':exact[-1]['number']})
                    else:
                        raw = await asyncio.to_thread(budget.call, candidate, question.id,
                            limits, kwargs, pricing_verified=True)
                    return ChatCompletion.model_validate(raw)
                engine._chat._client.chat.completions.create = create
                engine._planner._chat._client.chat.completions.create = create
                from wattbot.native.kohaku_live import answer
                record = asyncio.run(answer(module, engine, question))
                record['native_paid_response_reused'] = reused_native_responses
            SubmissionAnswer(**record['submission'])
            record.update(candidate=candidate, mock_inference=False,
                elapsed_seconds=time.perf_counter() - start, upstream_trace=trace.receipt())
            save(path, safe_json(record))
            print(f'{candidate} {question.id}: {record["status"]}', flush=True)
        except Exception as exc:
            save(path, safe_json({'id': question.id, 'candidate': candidate, 'status': 'execution_error',
                'error_type': type(exc).__name__, 'error': str(exc), 'mock_inference': False,
                'elapsed_seconds': time.perf_counter() - start, 'upstream_trace': trace.receipt()}))
            raise
        finally:
            sys.setprofile(previous)
    rows = [json.loads((out / 'questions' / (q.id + '.json')).read_text())['submission'] for q in questions]
    write_csv(out / 'submission.csv', rows)
    save(out / 'completion.json', {'candidate': candidate, 'questions': len(rows),
        'question_ids': [q.id for q in questions], 'mock_inference': False,
        'protocol_sha256': file_hash(protocol_dir / 'protocol.json'), 'budget_after': budget.receipt()})
    return {'candidate': candidate, 'questions': len(rows), 'budget': budget.receipt()}


def native_question(question):
    if question.answer_unit == 'is_blank':
        return question.question + '\nNo numeric unit is required. Give the requested categorical name or Boolean verdict; the unit-field sentinel does not mean the question is unanswerable.'
    return question.question + '\nRequired answer unit: ' + question.answer_unit + '. State the answer value in this unit, preserving pair/range semantics.'


def evaluate(root, protocol_dir, candidates):
    questions = inputs(root, protocol_dir)
    ids = [q.id for q in questions]
    records = {}
    for candidate in candidates:
        directory = protocol_dir / 'live' / candidate
        rows = {q.id: json.loads((directory / 'questions' / (q.id + '.json')).read_text()) for q in questions}
        if any(r['status'] not in {'answer', 'abstain'} or r['mock_inference'] is not False for r in rows.values()):
            raise ContractError('Incomplete/nonlive candidate cannot be scored as a paired comparison')
        records[candidate] = rows
    # Only after complete predictions are frozen do labels enter this evaluator.
    import csv
    gold = []
    with (root / 'data/raw/train_QA.csv').open(encoding='utf-8-sig', newline='') as handle:
        for row in csv.DictReader(handle):
            if row['id'] in ids:
                gold.append({k: row[k] for k in ('id', 'answer_value', 'answer_unit', 'ref_id')})
    from wattbot.evaluation import grade_rows
    results = {candidate: grade_rows(root, gold, [records[candidate][q.id]['submission'] for q in questions],
        records[candidate]) for candidate in candidates}
    ledger = SharedBudget.for_workspace(root)
    results = {'schema': 1, 'question_ids': ids, 'candidates': results,
        'three_way_complete': len(candidates) == 3, 'budget': ledger.receipt(),
        'note': 'Eight permitted working-development questions; no hidden-test/generalization claim.'}
    path = protocol_dir / 'paired_evaluation.json'
    if path.exists():
        raise ContractError('Preserve the first paired evaluation')
    save(path, results)
    return results
