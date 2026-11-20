"""Executable Windows harness probes, including a deliberately stalled test."""
import asyncio
import importlib.util
import os
from pathlib import Path
import subprocess
import sys

import pytest

RUNNER = Path(__file__).resolve().parents[1] / 'outputs/research/semantic_evidence_program/step5/local_continuation_20261118/local_runner.py'


def test_harness_propagates_async_assertions_and_enforces_unresolved_deadline(tmp_path):
    probe = tmp_path / 'test_probe.py'
    probe.write_text('import asyncio\n'
        'def test_assertion():\n'
        ' async def inner():\n'
        '  await asyncio.sleep(.01)\n'
        '  assert False, "intentional async assertion"\n'
        ' asyncio.run(inner())\n'
        'def test_unresolved():\n'
        ' async def inner():\n'
        '  await asyncio.Future()\n'
        ' asyncio.run(inner())\n')
    command = [sys.executable, '-B', str(RUNNER), 'worker', '-p', 'no:cacheprovider', '-q']
    failure = subprocess.run(command + [str(probe)+'::test_assertion'], capture_output=True, timeout=10)
    assert failure.returncode == 1
    assert b'intentional async assertion' in failure.stdout
    # Shorten the child's real deadline so the parent retains its independent 20s bound.
    stalled = subprocess.run(command + [str(probe)+'::test_unresolved'], capture_output=True, timeout=5,
        env=dict(os.environ, STEP5_HARD_DEADLINE_SECONDS='.3'))
    assert stalled.returncode == 124
    assert b'HARD DEADLINE' in stalled.stdout + stalled.stderr


def test_liveness_policy_preserves_await_results_and_timeouts():
    spec = importlib.util.spec_from_file_location('step5_local_runner', RUNNER)
    runner = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(runner)
    async def computation():
        result = await asyncio.gather(asyncio.sleep(.01, result=3), asyncio.sleep(.02, result=4))
        with pytest.raises(asyncio.TimeoutError):
            await asyncio.wait_for(asyncio.Future(), .02)
        return result
    outputs = []
    for policy in (asyncio.DefaultEventLoopPolicy(), runner.LivenessPolicy()):
        loop = policy.new_event_loop()
        try:
            outputs.append(loop.run_until_complete(computation()))
        finally:
            loop.close()
    assert outputs == [[3, 4], [3, 4]]
