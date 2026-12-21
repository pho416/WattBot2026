"""Thin native PaperQA agent entry point and an explicitly synthetic wiring gate.

All planning, search, evidence retrieval, summarization orchestration, synthesis,
citation binding and stopping belong to pinned upstream code. The offline gate
injects synthetic responses only at the model transport, never as predictions.
It does not certify the configured real embedding/generation models or accuracy.
"""
from __future__ import annotations

import asyncio
from collections import Counter
from contextlib import contextmanager
import json
import os
from pathlib import Path
import shutil
import sys
import time

from wattbot.contracts import ContractError
from wattbot.common import workspace_path
from wattbot.native.paperqa_runtime import installed_source_check
from wattbot.native.paperqa_sources import PaperQASource, UPSTREAM_COMMIT
from wattbot.storage import save
from wattbot.native.backbone_protocol import reference_pin


@contextmanager
def native_model_transport(completion):
    """Adapt only LiteLLM's remote boundary; retain Aviary/native model parsing.

    Remote embedding and other inference APIs fail closed. The configured
    upstream embedding implementation must run locally in this text-only gate.
    """
    import litellm

    async def acompletion(*args, **kwargs):
        if args:
            raise ContractError('Native completion must use named request fields')
        raw = await completion(kwargs)
        result = litellm.ModelResponse(**raw)
        result._hidden_params['response_cost'] = raw.get('usage', {}).get('cost', 0)
        return result

    def denied(*args, **kwargs):
        raise ContractError('Inference boundary has no approved transport/budget')

    async def adenied(*args, **kwargs):
        return denied(*args, **kwargs)

    replacements = {'acompletion': acompletion, 'completion': denied,
                    'aembedding': adenied, 'embedding': denied,
                    'aresponses': adenied, 'responses': denied}
    previous = {name: getattr(litellm, name) for name in replacements if hasattr(litellm, name)}
    try:
        for name in previous:
            setattr(litellm, name, replacements[name])
        yield
    finally:
        for name, original in previous.items():
            setattr(litellm, name, original)


class NativeTrace:
    """Source-mapped call events and caller edges, including coroutine resumptions."""
    def __init__(self):
        self.calls = Counter()
        self.order = []
        self.edges = Counter()

    @staticmethod
    def symbol(frame):
        path = Path(frame.f_code.co_filename)
        packages = {'paperqa', 'aviary', 'lmi', 'kohakurag'}
        index = next((i for i, part in enumerate(path.parts) if part in packages), None)
        if index is None:
            return None
        return (Path(*path.parts[index:]).as_posix(), frame.f_code.co_qualname,
                frame.f_code.co_firstlineno)

    def profile(self, frame, event, arg):
        if event != 'call' or (key := self.symbol(frame)) is None:
            return
        if key not in self.calls:
            self.order.append(key)
        self.calls[key] += 1
        if frame.f_back is not None and (caller := self.symbol(frame.f_back)):
            self.edges[caller, key] += 1

    def receipt(self):
        def row(key):
            return dict(file=key[0], function=key[1], line=key[2])
        return {'functions': [dict(**row(k), call_events=self.calls[k]) for k in self.order],
                'edges': [dict(caller=row(a), callee=row(b), call_events=n)
                          for (a, b), n in self.edges.items()],
                'counting': 'Call events include coroutine resumptions, not API requests/invocation counts.'}


async def agent_query(question, settings, completion, **callbacks):
    """Execute the real agent_query → run_agent → run_aviary_agent path."""
    from paperqa.agents.main import agent_query as upstream_query
    with native_model_transport(completion):
        return await upstream_query(question, settings=settings, agent_type='ToolSelector', **callbacks)


def budgeted_model_transport(budget, limits, question_id, *, pricing_verified=False):
    """Bind every native planning/summary/synthesis call to one shared ledger.

    The real transport also requires immutable passing fidelity evidence from
    SharedBudget.authorize_fidelity. No live caller is exposed by the CLI.
    """
    async def completion(kwargs):
        return await asyncio.to_thread(budget.call, 'paperqa_source_native',
            question_id, limits, kwargs, pricing_verified=pricing_verified)
    return completion


class SyntheticCompletion:
    """Fixture for transport wiring only; it must never be used for evaluation."""
    def __init__(self):
        self.state = None
        self.decisions = 0
        self.requests = []
        self.actions = []

    async def reset(self, state):
        self.state = state

    async def action(self, message, state):
        self.actions.append(message.model_dump(mode='json'))

    async def __call__(self, kwargs):
        self.requests.append({'model': kwargs.get('model'),
            'tool_names': [t['function']['name'] for t in kwargs.get('tools', [])],
            'response_format': kwargs.get('response_format')})
        if kwargs.get('tools'):
            steps = [('paper_search', {'query': 'water consumption', 'min_year': None, 'max_year': None}),
                ('gather_evidence', {'question': self.state.session.question}),
                ('gen_answer', {}), ('complete', {'has_successful_answer': True})]
            if self.decisions >= len(steps):
                raise ContractError('Synthetic fixture exhausted; no live fallback')
            name, arguments = steps[self.decisions]
            self.decisions += 1
            message = {'role': 'assistant', 'content': None, 'tool_calls': [{
                'id': f'synthetic-call-{self.decisions}', 'type': 'function',
                'function': {'name': name, 'arguments': json.dumps(arguments)}}]}
            reason = 'tool_calls'
        elif self.decisions == 2 or kwargs.get('response_format'):
            message = {'role': 'assistant', 'content': json.dumps({
                'summary': 'Synthetic context for orchestration testing only.', 'relevance_score': 8})}
            reason = 'stop'
        else:
            if not self.state.session.contexts:
                raise ContractError('Native gather produced no contexts in synthetic wiring check')
            citation = self.state.session.contexts[0].id
            message = {'role': 'assistant', 'content': f'Synthetic wiring response ({citation}).'}
            reason = 'stop'
        return {'id': f'synthetic-response-{len(self.requests)}', 'model': kwargs['model'],
            'object': 'chat.completion', 'created': 0,
            'choices': [{'index': 0, 'message': message, 'finish_reason': reason}],
            'usage': {'prompt_tokens': 0, 'completion_tokens': 0, 'total_tokens': 0, 'cost': 0}}


def offline_check(root: Path, output: Path, reference: Path, boundary: Path):
    """Copy the preserved full-corpus index and execute a synthetic native loop."""
    reference_pin(reference, UPSTREAM_COMMIT)
    output.mkdir(parents=True, exist_ok=False)
    overrides = {'PQA_HOME': str(output), 'LITELLM_LOCAL_MODEL_COST_MAP': 'True',
                 'HF_HUB_OFFLINE': '1', 'TRANSFORMERS_OFFLINE': '1'}
    old_env = {k: os.environ.get(k) for k in overrides}
    os.environ.update(overrides)
    old_profile = sys.getprofile()
    trace = NativeTrace()
    mock = SyntheticCompletion()
    start = time.perf_counter()
    import psutil
    process = psutil.Process()
    resources_before = {'logical_cpus': psutil.cpu_count(),
                        'available_ram_bytes': psutil.virtual_memory().available}
    try:
        source_receipt = installed_source_check(reference)
        prior = json.loads((boundary / 'native_boundary.json').read_text(encoding='utf-8'))
        if (prior.get('documents') != 122 or prior.get('source_chunks') != 10765 or
                prior['installed_source']['upstream_commit'] != UPSTREAM_COMMIT):
            raise ContractError('Prepared full-corpus native boundary receipt mismatch')
        source_index = workspace_path(root, prior['settings']['agent']['index']['index_directory'])
        if not source_index.is_dir():
            raise ContractError('Prepared native PaperQA index is unavailable; no implicit rebuild')
        shutil.copytree(source_index, output / 'tantivy')
        from paperqa import Settings
        # Native sparse vectors exercise NumPy similarity/MMR without claiming
        # equivalence to the default cloud dense embedding model.
        model = 'openrouter/deepseek/deepseek-v4.1-flash-1017'
        settings = Settings(llm=model, summary_llm=model, embedding='sparse',
            llm_config={'max_tokens': 4096}, summary_llm_config={'max_tokens': 4096},
            parsing={'defer_embedding': True},
            agent={'agent_llm': model, 'agent_llm_config': {'max_tokens': 4096,
                'router_kwargs': {'num_retries': 0}}, 'max_timesteps': 8,
                'timeout': 120, 'rebuild_index': False, 'index': {
                'name': prior['settings']['agent']['index']['name'],
                'paper_directory': str(root / 'data/papers'),
                'index_directory': str(output / 'tantivy'), 'sync_with_paper_directory': False}})
        save(output / 'settings.json', settings.model_dump(mode='json'))
        sys.setprofile(trace.profile)
        response = asyncio.run(agent_query('What environmental resources are discussed by the papers?',
            settings, mock, on_env_reset_callback=mock.reset, on_agent_action_callback=mock.action))
        session = response.session
        sources = [PaperQASource.from_upstream(c.text) for c in session.contexts]
        functions = {row['function'] for row in trace.receipt()['functions']}
        required = {'agent_query', 'run_agent', 'run_aviary_agent', 'PaperSearch.paper_search',
            'GatherEvidence.gather_evidence', 'Docs.aget_evidence', 'map_fxn_summary',
            'GenerateAnswer.gen_answer', 'Docs.aquery',
            'PQASession.populate_formatted_answers_and_bib_from_raw_answer', 'Complete.complete'}
        missing = sorted(required - functions)
        if missing or not session.used_contexts or not sources or mock.decisions != 4:
            raise ContractError(f'Incomplete native synthetic wiring: missing={missing}')
        result = {'schema': 1, 'upstream_commit': UPSTREAM_COMMIT,
            'source_check': source_receipt, 'settings': settings.model_dump(mode='json'),
            'mock_inference': True, 'paid_api_calls': 0, 'model_transport_calls': len(mock.requests),
            'faithful_live_inference_demonstrated': False, 'accuracy_measured': False,
            'corpus_documents': prior['documents'], 'corpus_chunks': prior['source_chunks'],
            'tool_invocations': mock.actions, 'model_boundaries': mock.requests,
            'trace': trace.receipt(), 'native_status': response.status,
            'context_sources': [{'doc_id': s.doc_id, 'page': s.page,
                'source_sha256': s.packet().source_sha256, 'name': s.name} for s in sources],
            'used_contexts': sorted(session.used_contexts),
            'synthetic_session': session.model_dump(mode='json'),
            'elapsed_seconds': time.perf_counter() - start,
            'resources': resources_before | {'process_memory': process.memory_info()._asdict()},
            'deviations': ['Synthetic model responses; fixture decisions are not autonomous real planning',
                'Native sparse embedding replaces unvalidated default cloud dense embeddings only in this offline check',
                'Prepared pre-chunked source ingestion; no new native PDF reading or media interpretation',
                'Eight-step/120-second limit and zero LiteLLM transport retries; native malformed-action retry loop remains',
                'Reset remains in the default tool list but was not selected by the fixture'],
            'gate_result': 'WIRING_ONLY; Gates 2-4 for both real candidates remain uncertified'}
        save(output / 'native_agent_wiring.json', result)
        return {'report': str(output / 'native_agent_wiring.json'), 'paid_api_calls': 0,
                'mock_transport_calls': len(mock.requests), 'native_contexts': len(sources),
                'live_equivalence': False}
    except Exception as exc:
        from wattbot.generation.llm_io import redact
        save(output / 'failure.json', {'error_type': type(exc).__name__,
            'error': redact(str(exc), os.environ.get('OPENROUTER_API_KEY', '')),
            'paid_api_calls': 0, 'mock_inference': True,
            'trace': trace.receipt(), 'model_boundaries': mock.requests,
            'tool_invocations': mock.actions})
        raise
    finally:
        sys.setprofile(old_profile)
        for key, value in old_env.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
