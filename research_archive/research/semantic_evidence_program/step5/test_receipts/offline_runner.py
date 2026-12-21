"""Step 05 offline harness with real per-test deadlines and loop liveness timers."""
import asyncio
import faulthandler
import json
import os
from pathlib import Path
import signal
import socket
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[5]
RECEIPTS = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'tests'))
for name in ('HF_HUB_OFFLINE', 'TRANSFORMERS_OFFLINE', 'HF_HUB_DISABLE_TELEMETRY', 'PYTHONDONTWRITEBYTECODE'):
    os.environ[name] = '1'


def offline_guard(event, args):
    if event in ('socket.connect', 'socket.sendto') and args[0].family in (socket.AF_INET, socket.AF_INET6):
        with (RECEIPTS / 'blocked_network_attempts.jsonl').open('a') as output:
            output.write(json.dumps({'event': event, 'pid': os.getpid()}) + '\n')
        raise AssertionError('Step 05 forbids physical provider/network dispatch')


sys.addaudithook(offline_guard)


class OfflineLoopPolicy(asyncio.DefaultEventLoopPolicy):
    def new_event_loop(self):
        loop = super().new_event_loop()
        def pulse():
            if not loop.is_closed():
                loop.call_later(0.05, pulse)
        loop.call_later(0.05, pulse)
        return loop


asyncio.set_event_loop_policy(OfflineLoopPolicy())


class HardTestDeadline(BaseException):
    pass


class Deadlines:
    def pytest_runtest_setup(self, item):
        self.nodeid = item.nodeid
        self.previous_handler = signal.signal(signal.SIGALRM, self.expired)
        signal.setitimer(signal.ITIMER_REAL, 15)

    def expired(self, *_args):
        faulthandler.dump_traceback()
        raise HardTestDeadline('Step 05 hard test deadline exceeded for ' + self.nodeid)

    def pytest_runtest_logfinish(self, nodeid, location):
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, self.previous_handler)


if __name__ == '__main__':
    import pytest
    basetemp = tempfile.mkdtemp(prefix='wattbot-step5-', dir=os.environ.get('TMPDIR', str(RECEIPTS)))
    raise SystemExit(pytest.main(['--basetemp', basetemp, *sys.argv[1:]], plugins=[Deadlines()]))
