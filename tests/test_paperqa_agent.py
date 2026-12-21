"""Verify native transport parsing/restoration with synthetic responses only."""
import asyncio

import pytest

from wattbot.contracts import ContractError
from wattbot.native.paperqa_agent import native_model_transport


def test_actual_litellm_tool_schema_and_parser_are_retained():
    litellm = pytest.importorskip('litellm')
    from aviary.core import ToolRequestMessage
    from lmi import LiteLLMModel
    from aviary.core import Message, Tool
    observed = []
    async def transport(kwargs):
        observed.append(kwargs)
        return {'id': 'synthetic', 'model': 'openrouter/vendor/model',
            'choices': [{'index': 0, 'finish_reason': 'tool_calls', 'message': {
                'role': 'assistant', 'content': None, 'tool_calls': [{'id': 'test',
                    'type': 'function', 'function': {'name': 'complete',
                    'arguments': '{"has_successful_answer": true}'}}]}}],
            'usage': {'cost': 0, 'prompt_tokens': 1, 'completion_tokens': 1, 'total_tokens': 2}}
    def complete(has_successful_answer: bool) -> str:
        """Finish a synthetic test.

        Args:
            has_successful_answer: Whether the synthetic answer succeeded.
        """
        return 'complete'
    tools = [Tool.from_function(complete)]
    original = litellm.acompletion
    with native_model_transport(transport):
        result = asyncio.run(LiteLLMModel(name='openrouter/vendor/model').call_single(
            [Message(role='user', content='Synthetic wiring test')], tools=tools))
    assert litellm.acompletion is original
    assert observed[0]['tools'][0]['function']['name'] == 'complete'
    assert observed[0]['tools'][0]['function']['parameters']['required'] == ['has_successful_answer']
    assert isinstance(result.messages[0], ToolRequestMessage)
    assert result.messages[0].tool_calls[0].function.name == 'complete'


def test_alternate_unapproved_inference_boundaries_fail_closed():
    litellm = pytest.importorskip('litellm')
    async def unused(kwargs):
        pytest.fail('unapproved API dispatched')
    original = litellm.aembedding
    with native_model_transport(unused):
        with pytest.raises(ContractError, match='no approved transport'):
            asyncio.run(litellm.aembedding(model='unknown', input=['test']))
        with pytest.raises(ContractError):
            litellm.completion(model='unknown', messages=[])
    assert litellm.aembedding is original
