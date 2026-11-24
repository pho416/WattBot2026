"""Execution-order driver for the pinned ``eval.answer`` phase (see EXECUTION_AMENDMENT_001.json).

``eval.answer`` performs its offline request rebuild (which switches the HF cache env to the
authenticated Jina cache) before ``_paid_setup``; ``configure_native_environment`` inside the
Stage 9 live preflight then refuses ("Transformers imported with another cache"). The Stage 9
executor runs the live preflight first. This driver does exactly that: it runs the unchanged
``_paid_setup`` once in a fresh process under the provider-only network guard, then runs the
unchanged ``answer`` with that setup. No prompt, retrieval, request, budget or scoring logic is
changed; ``answer`` still rebuilds every request and stops on any hash difference.
"""
import asyncio
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from repro.native_a_vs_bd_c2 import eval as ev  # noqa: E402


def main(run):
    run = Path(run).resolve()
    with ev.ProviderOnlyGuard() as guard:
        setup = ev._paid_setup(run)
    if guard.attempts:
        raise ev.ContractError(f'Unauthorized host during live preflight: {guard.attempts}')
    ev._paid_setup = lambda _run: setup
    return asyncio.run(ev.answer(run))


if __name__ == '__main__':
    try:
        print(json.dumps(main(sys.argv[1]), indent=2, default=str))
    except Exception as exc:
        print(f'{type(exc).__name__}: {exc}', file=sys.stderr)
        raise SystemExit(2)
