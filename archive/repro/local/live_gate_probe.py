"""Free production route/credit/accounting gate. Never calls a completion API."""
import argparse
import json
from pathlib import Path, PureWindowsPath
import sys
import traceback
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from wattbot.generation import api_budget
from wattbot.common import file_hash
from wattbot.generation.openrouter_resume import load_openrouter
from wattbot.native.submission_run import canonical_credit_route


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--receipts', type=Path, required=True)
    args = parser.parse_args()
    out = args.receipts.resolve()
    out.mkdir(parents=True, exist_ok=True)
    original = api_budget.workspace_path
    paths = []
    def local_ledger_path(root, value):
        windows = PureWindowsPath(str(value))
        prefix = PureWindowsPath('E:/WattBot2026')
        if tuple(p.casefold() for p in windows.parts[:len(prefix.parts)]) == tuple(p.casefold() for p in prefix.parts):
            tail = windows.parts[len(prefix.parts):]
            if '..' in tail:
                raise ValueError('Ledger path escapes old workspace')
            result = root.joinpath(*tail).resolve()
            if not result.is_relative_to(root):
                raise ValueError('Ledger path escapes current workspace')
            paths.append({'original': str(value), 'local': str(result), 'sha256': file_hash(result)})
            return result
        return original(root, value)
    config = json.loads((ROOT / 'configs/inference/candidate.json').read_text())
    result = {'physical_provider_calls': 0, 'new_spend_usd': '0.00', 'new_reservations_usd': '0.00'}
    try:
        load_openrouter(ROOT)
        result['secure_credential_load'] = 'PASS'
        with patch.object(api_budget, 'workspace_path', local_ledger_path):
            # Standalone smoke has at most $0.28 working exposure and $0.05
            # reserve; maximum charge stays below the user's $0.30 smoke cap.
            result['production_credit_route'] = canonical_credit_route(ROOT, {'limits': config['limits']},
                {'hard_cap': '.33', 'reserve': '.05'}, out / 'unused_new_budget.json')
        result['decision'] = 'LIVE_ACCOUNTING_GATE_PASS'
    except Exception as error:
        result.update(decision='LIVE_ACCOUNTING_GATE_BLOCKED', error_type=type(error).__name__, error=str(error))
        (out / 'live_gate.traceback.txt').write_text(traceback.format_exc(), encoding='utf-8')
    result['ledger_path_relocations'] = paths
    (out / 'LIVE_GATE_PROBE.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
    print(json.dumps(result, indent=2))
    return 0 if result['decision'].endswith('_PASS') else 1


if __name__ == '__main__':
    raise SystemExit(main())
