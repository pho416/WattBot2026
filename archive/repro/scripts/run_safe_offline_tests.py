"""Explicit checkpoint test selection, network denial and independent deadlines."""
import argparse
import asyncio
import faulthandler
import json
import os
from pathlib import Path
import signal
import socket
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'tests'))
for name in ('PYTHONDONTWRITEBYTECODE', 'HF_HUB_OFFLINE', 'TRANSFORMERS_OFFLINE', 'HF_HUB_DISABLE_TELEMETRY'):
    os.environ[name] = '1'


def deny_network(event, args):
    if event in ('socket.connect', 'socket.sendto') and args[0].family in (socket.AF_INET, socket.AF_INET6):
        raise AssertionError('Offline reproduction forbids physical network/provider calls')


sys.addaudithook(deny_network)


class LivenessPolicy(asyncio.DefaultEventLoopPolicy):
    def new_event_loop(self):
        loop = super().new_event_loop()
        def pulse():
            if not loop.is_closed():
                loop.call_later(0.05, pulse)
        loop.call_later(0.05, pulse)
        return loop


class HardDeadline(BaseException):
    pass


class Deadlines:
    def pytest_runtest_setup(self, item):
        self.nodeid = item.nodeid
        self.previous = signal.signal(signal.SIGALRM, self.expired)
        signal.setitimer(signal.ITIMER_REAL, 20)

    def expired(self, *_args):
        faulthandler.dump_traceback()
        raise HardDeadline('Offline test deadline exceeded for ' + self.nodeid)

    def pytest_runtest_logfinish(self, nodeid, location):
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, self.previous)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--suite', choices=('smoke', 'focused', 'full', 'four-mode'), default='smoke')
    parser.add_argument('--allow-external-assets', action='store_true')
    args = parser.parse_args()
    os.chdir(ROOT)
    if args.suite in ('focused', 'full') and not args.allow_external_assets:
        parser.error('The selected suite requires restored external assets. Use --allow-external-assets after verification.')
    if sys.platform != 'linux':
        parser.error('Run this Linux signal/deadline harness in WSL2 or Linux.')
    asyncio.set_event_loop_policy(LivenessPolicy())
    import pytest
    if args.suite == 'four-mode':
        from test_semantic_proof_integration import four_mode_receipt
        with pytest.MonkeyPatch.context() as patch:
            receipt = four_mode_receipt(patch)
        print(json.dumps(receipt, indent=2))
        return 0
    selections = json.loads((ROOT / 'archive/repro/checkpoint_20261118/TEST_SELECTION.json').read_text())
    with tempfile.TemporaryDirectory(prefix='packaging-smoke-', dir=ROOT / 'repro/receipts') as scratch:
        return pytest.main(['-p', 'no:cacheprovider', '--basetemp', scratch, '-q',
                            *selections[args.suite]], plugins=[Deadlines()])


if __name__ == '__main__':
    raise SystemExit(main())
