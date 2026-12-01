"""CLI for the canonical CP profiles.

  python -m repro.cp_runtime.run_profile assemble-input --rows R.json --visual-outputs V.json [--p0-queries P.json] --out IN.json
  python -m repro.cp_runtime.run_profile build  --input IN.json --out DIR          # zero-inference CP request build
  python -m repro.cp_runtime.run_profile run --profile {frozen_cp,candidate_v2} --input IN.json --out DIR \
         --cap-usd 0.0985 --existing-reservation-usd 0 --live --i-authorize-paid-calls

IN.json: {"rows":[{id,question,answer_unit}], "p0_queries_by_q":{qid:[...]}, "visual_receipts_by_q":{qid:{...}}}
(``run`` ignores p0_queries_by_q: P0 is generated through the budgeted dispatch.) Paid dispatch is fail-closed: it needs
--live, --i-authorize-paid-calls and $OPENROUTER_API_KEY, and every call is reserved against --cap-usd by the ledger.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import urllib.request
from decimal import Decimal
from pathlib import Path

OPENROUTER_URL = 'https://openrouter.ai/api/v1/chat/completions'


def build(inp: dict, out: Path, cfg=None) -> list[dict]:
    from repro.stage17.submit_pipeline import SubmissionPipelineConfig, run_unified_pipeline
    cfg = cfg or SubmissionPipelineConfig(enable_rafr_visual=True, enable_vl_reranker=True)
    for k in ('rows', 'p0_queries_by_q', 'visual_receipts_by_q'):
        if k not in inp:
            raise SystemExit(f'input missing {k!r}')
    from repro.cp_runtime.frozen_b5 import frozen_b5_config
    with frozen_b5_config():
        result = asyncio.run(run_unified_pipeline(mode='validate', out_dir=out, cfg=cfg, dry_run=True, cp_offline_inputs=inp))
    return [json.loads(l) for l in Path(result['checkpoint']).read_text().splitlines() if l.strip()]


def assemble_input(rows: list, p0_queries: dict, visual_outputs: list) -> dict:
    """Validated run input. Visual receipts must come from the pinned Qwen3.5-9B revision; a question without V1
    evidence needs an explicit entry ({"question_id":..,"v1_evidence":null}) which becomes an empty receipt.
    Saved P0 queries are only needed by the zero-inference ``build`` command (``run`` dispatches P0 itself)."""
    from repro.cp_runtime import visual_assets as va
    pinned = va.manifest()['models']['qwen_v1_a1e0']['revision']
    receipts = {}
    for v in visual_outputs:
        qid = v.get('question_id')
        if not qid or qid in receipts:
            raise ValueError(f'visual output without unique question_id: {qid!r}')
        if v.get('v1_evidence') and v.get('model_revision') != pinned:
            raise ValueError(f'{qid}: visual receipt from unpinned model revision {v.get("model_revision")!r}')
        if v.get('v1_evidence') and not v.get('figure_id'):
            raise ValueError(f'{qid}: visual evidence without figure_id')
        receipts[qid] = v if v.get('v1_evidence') else {}
    ids = [r['id'] for r in rows]
    if len(set(ids)) != len(ids):
        raise ValueError('duplicate row ids')
    missing = [i for i in ids if i not in receipts]
    if missing:
        raise ValueError(f'no explicit visual-stage receipt for {missing}; fabricating an empty one is refused')
    return {'rows': rows, 'p0_queries_by_q': {k: v for k, v in p0_queries.items() if k in ids}, 'visual_receipts_by_q': receipts}


def http_transport(api_key: str):
    def send(body: dict) -> dict:
        req = urllib.request.Request(OPENROUTER_URL, data=json.dumps(body, ensure_ascii=False).encode('utf-8'), method='POST',
                                     headers={'Authorization': f'Bearer {api_key}', 'Content-Type': 'application/json'})
        with urllib.request.urlopen(req, timeout=180) as r:
            return json.loads(r.read().decode('utf-8'))
    return send


def run(a) -> int:
    from repro.cp_runtime.mock_pipeline import stage17_builder
    from repro.cp_runtime.profiles import CPProfileRun
    from repro.stage17.submit_pipeline import load_metadata_index
    if not (a.live and a.i_authorize_paid_calls):
        raise SystemExit('refusing: paid dispatch needs both --live and --i-authorize-paid-calls')
    key = os.environ.get('OPENROUTER_API_KEY')
    if not key:
        raise SystemExit('OPENROUTER_API_KEY is not set')
    inp = json.loads(Path(a.input).read_text())
    meta = load_metadata_index()
    runner = CPProfileRun(out_dir=Path(a.out), cap=Decimal(a.cap_usd), transport=http_transport(key),
                          existing_reservation=Decimal(a.existing_reservation_usd))
    for row in inp['rows']:
        build_cp = stage17_builder(row, visual_record=inp['visual_receipts_by_q'][row['id']], build_dir=Path(a.out) / 'build')
        rec = runner.run_profile_case(row, profile=a.profile, build_cp_request=build_cp, metadata_index=meta)
        print(row['id'], rec['status'], rec['prediction'].get('answer_value'))
    print(json.dumps(runner.ledger.summary()))
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)
    b = sub.add_parser('build'); b.add_argument('--input', required=True); b.add_argument('--out', required=True)
    c = sub.add_parser('assemble-input', help='Validate rows + visual outputs (+ optional saved P0 queries) into run input')
    c.add_argument('--rows', required=True); c.add_argument('--visual-outputs', required=True); c.add_argument('--out', required=True)
    c.add_argument('--p0-queries', help='JSON {qid:[queries]}; required only for the zero-inference build command')
    r = sub.add_parser('run'); r.add_argument('--profile', choices=['frozen_cp', 'candidate_v2'], required=True)
    r.add_argument('--input', required=True); r.add_argument('--out', required=True)
    r.add_argument('--cap-usd', required=True); r.add_argument('--existing-reservation-usd', default='0')
    r.add_argument('--live', action='store_true'); r.add_argument('--i-authorize-paid-calls', action='store_true')
    a = ap.parse_args(argv)
    if a.cmd == 'assemble-input':
        out = assemble_input(json.loads(Path(a.rows).read_text()), json.loads(Path(a.p0_queries).read_text()) if a.p0_queries else {},
                             json.loads(Path(a.visual_outputs).read_text()))
        Path(a.out).write_text(json.dumps(out, indent=1, ensure_ascii=False) + '\n')
        print(f"wrote {a.out}: {len(out['rows'])} rows, {sum(1 for v in out['visual_receipts_by_q'].values() if v)} with V1 evidence")
        return 0
    if a.cmd == 'build':
        recs = build(json.loads(Path(a.input).read_text()), Path(a.out))
        print(json.dumps([{k: r['receipt'].get(k) for k in ('final_request_sha256', 'final_wire_bytes')} | {'qid': r['question_id']} for r in recs], indent=1))
        return 0
    return run(a)


if __name__ == '__main__':
    raise SystemExit(main())
