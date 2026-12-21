"""Reproducible Step 04 offline test harness, including spawned children."""
import faulthandler
import json
import os
from pathlib import Path
import selectors
import socket
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[5]
RECEIPTS = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'tests'))
os.environ['PYTHONDONTWRITEBYTECODE'] = '1'
os.environ['HF_HUB_OFFLINE'] = '1'
os.environ['TRANSFORMERS_OFFLINE'] = '1'
os.environ['HF_HUB_DISABLE_TELEMETRY'] = '1'


def offline_guard(event, args):
    if event == 'socket.connect' and args[0].family in (socket.AF_INET, socket.AF_INET6):
        with (RECEIPTS / 'blocked_network_attempts.jsonl').open('a') as output:
            output.write(json.dumps({'pid': os.getpid(), 'event': event}) + '\n')
        raise AssertionError('Real network dispatch prohibited by Step 04 offline authorization')


sys.addaudithook(offline_guard)
# Existing asyncio executor callbacks can stall an unbounded selector wait on
# this host. Polling changes wakeup latency while preserving awaited outcomes.
original_select = selectors.DefaultSelector.select


def bounded_select(self, timeout=None):
    return original_select(self, 0.1 if timeout is None else min(timeout, 0.1))


selectors.DefaultSelector.select = bounded_select


if __name__ == '__main__':
    import pytest
    faulthandler.dump_traceback_later(45, repeat=False)
    basetemp = tempfile.mkdtemp(prefix='wattbot-step4-', dir=os.environ.get('TMPDIR', str(RECEIPTS)))
    try:
        exit_code = pytest.main(['--basetemp', basetemp, *sys.argv[1:]])
    finally:
        faulthandler.cancel_dump_traceback_later()
    raise SystemExit(exit_code)
