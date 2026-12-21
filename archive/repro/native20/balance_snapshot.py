"""Read-only OpenRouter credit snapshot for reconciling a failed ledger entry (no inference; key never printed).

Appends BALANCE_SNAPSHOT_<n>.json to the run directory with balance = total_credits - total_usage, the run ledger's
completed charges, and the expected balance with/without the failed entry, anchored to the pre-planner snapshot in
live_preflight.json (sole-writer confirmed by the user for this run).
"""
from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from wattbot.native.bd_c2_builder import ProviderOnlyGuard  # noqa: E402


def main(run):
    run = Path(run).resolve()
    from wattbot.generation.openrouter_resume import load_openrouter
    from wattbot.native.submission_run import free_get
    load_openrouter(ROOT)
    with ProviderOnlyGuard() as g:
        credits = free_get('https://openrouter.ai/api/v1/credits', True)['data']
    balance = Decimal(str(credits['total_credits'])) - Decimal(str(credits['total_usage']))
    anchor = json.loads((run / 'live_preflight.json').read_text())
    ledger = json.loads((ROOT / 'outputs/research/backbone_api_budget/allocations' / f'canonical_{run.name}' /
                         'global_budget.json').read_text())['entries']
    completed = sum((Decimal(e['actual_cost']) for e in ledger if e['status'] == 'completed'), Decimal(0))
    failed = [e for e in ledger if e['status'] != 'completed']
    start = Decimal(anchor['account_balance'])
    snap = {'checked_at': datetime.now(timezone.utc).isoformat(), 'balance_now': str(balance),
            'anchor_balance_before_planner': str(start), 'anchor_checked_at': anchor['checked_at'],
            'ledger_completed_charges': str(completed), 'observed_spend_since_anchor': str(start - balance),
            'unexplained_spend_vs_completed_ledger': str(start - balance - completed),
            'failed_entries': [{'number': e['number'], 'question_id': e['question_id'], 'candidate': e['candidate'],
                                'reservation_dollars': e['reservation_dollars']} for e in failed],
            'blocked_hosts': g.attempts, 'inference_requests': 0}
    n = len(list(run.glob('BALANCE_SNAPSHOT_*.json'))) + 1
    (run / f'BALANCE_SNAPSHOT_{n:03d}.json').write_text(json.dumps(snap, indent=1) + '\n', encoding='utf-8')
    print(json.dumps(snap, indent=1))


if __name__ == '__main__':
    main(sys.argv[1])
