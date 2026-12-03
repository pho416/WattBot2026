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


def build(inp: dict, out: Path, cfg=None, rafr_cache_seed=None) -> list[dict]:
    from repro.stage17.submit_pipeline import SubmissionPipelineConfig, run_unified_pipeline
    cfg = cfg or SubmissionPipelineConfig(enable_rafr_visual=True, enable_vl_reranker=True)
    for k in ('rows', 'p0_queries_by_q', 'visual_receipts_by_q'):
        if k not in inp:
            raise SystemExit(f'input missing {k!r}')
    from repro.cp_runtime.frozen_b5 import frozen_b5_config
    with frozen_b5_config():
        result = asyncio.run(run_unified_pipeline(mode='validate', out_dir=out, cfg=cfg, dry_run=True, cp_offline_inputs=inp,
                                                  rafr_cache_seed_dir=rafr_cache_seed))
    return [json.loads(l) for l in Path(result['checkpoint']).read_text().splitlines() if l.strip()]


def assemble_input(rows: list, p0_queries: dict, visual_outputs: list, p1_queries: dict | None = None) -> dict:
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
    return {'rows': rows, 'p0_queries_by_q': {k: v for k, v in p0_queries.items() if k in ids}, 'visual_receipts_by_q': {k: receipts[k] for k in ids},
            'p1_queries_by_q': {k: v for k, v in (p1_queries or {}).items() if k in ids}}


def load_p1_queries(path) -> dict:
    """Saved P1 planner receipts (JSONL, e.g. outputs/research/stage18b1_20261127/STAGE18B1_PLANNER_RECEIPTS.jsonl) -> {qid: queries}."""
    out = {}
    for line in Path(path).read_text().splitlines():
        if line.strip():
            r = json.loads(line)
            if (r.get('planner_config') or {}).get('name') == 'P1':
                out[r['question_id']] = r['queries']
    return out


def http_transport(api_key: str):
    def send(body: dict) -> dict:
        req = urllib.request.Request(OPENROUTER_URL, data=json.dumps(body, ensure_ascii=False).encode('utf-8'), method='POST',
                                     headers={'Authorization': f'Bearer {api_key}', 'Content-Type': 'application/json'})
        with urllib.request.urlopen(req, timeout=180) as r:
            return json.loads(r.read().decode('utf-8'))
    return send


def run(a) -> int:
    from repro.cp_runtime.profiles import stage17_builder_with_inputs
    from repro.cp_runtime.profiles import CPProfileRun
    from repro.stage17.submit_pipeline import load_metadata_index
    if not (a.live and a.i_authorize_paid_calls):
        raise SystemExit('refusing: paid dispatch needs both --live and --i-authorize-paid-calls')
    key = os.environ.get('OPENROUTER_API_KEY')
    if not key:
        raise SystemExit('OPENROUTER_API_KEY is not set')
    from repro.cp_runtime.pipeline_config import resolve_effective_config, validate_live_matches_registry
    validate_live_matches_registry()
    eff = resolve_effective_config(a.profile, a.planner_preset, a.planner_repair, verifier_mode=a.verifier, packer_mode=a.packer_top1, source_local_mode=a.source_local, slot_mode=a.slot_verifier)
    use_packer_top1 = eff.get('packer_mode', 'off') == 'on'
    use_verifier = eff.get('verifier_mode', 'off') == 'on'
    use_source_local = eff.get('source_local_mode', 'off') == 'on'
    use_slot = eff.get('slot_mode', 'off') == 'on'
    a.planner_repair = eff.get('planner_repair_mode', 'historical')
    if a.historical_p1_receipts and a.planner_repair != 'live_p1':
        raise SystemExit('--historical-p1-receipts is only used with --planner-repair live_p1 (historical mode reads p1_queries_by_q from the input)')
    out_dir = Path(a.out); out_dir.mkdir(parents=True, exist_ok=True)
    eff_path = out_dir / 'EFFECTIVE_CONFIG.json'
    if eff_path.exists():
        if json.loads(eff_path.read_text())['fingerprint'] != eff['fingerprint']:
            raise SystemExit('refusing: this output directory was started with a different effective configuration')
    else:
        eff_path.write_text(json.dumps(eff, indent=1, ensure_ascii=False) + '\n')
    print('effective config fingerprint', eff['fingerprint'], '|', a.profile, '| planner preset', a.planner_preset, '| repair', a.planner_repair, '| verifier', eff.get('verifier_mode', 'off'), '| packer top1', eff.get('packer_mode', 'off'), '| source-local', eff.get('source_local_mode', 'off'), '| slot', eff.get('slot_mode', 'off'), eff.get('challenger_notice', ''))
    live = a.planner_repair == 'live_p1'
    p1_receipts = None
    if live and a.historical_p1_receipts:
        from repro.cp_runtime.live_p1_repair import load_p1_receipts
        p1_receipts = load_p1_receipts(a.historical_p1_receipts)
    inp = json.loads(Path(a.input).read_text())
    meta = load_metadata_index()
    runner = CPProfileRun(out_dir=Path(a.out), cap=Decimal(a.cap_usd), transport=http_transport(key),
                          existing_reservation=Decimal(a.existing_reservation_usd))
    for row in inp['rows']:
        p1 = {} if live else (inp.get('p1_queries_by_q') or {})
        visual_cfg = None                        # None = production default (RAFR visual + VL reranker enabled)
        if getattr(a, 'visual', 'auto') == 'off':   # opt-in text-only mode; NOT the full multimodal production pipeline
            from repro.stage17.submit_pipeline import SubmissionPipelineConfig
            visual_cfg = SubmissionPipelineConfig(enable_rafr_visual=False, enable_vl_reranker=False)
        build_cp = stage17_builder_with_inputs(row, visual_record=inp['visual_receipts_by_q'][row['id']], build_dir=Path(a.out) / 'build',
                                               p1_queries_by_q=p1, rafr_cache_seed_dir=a.rafr_cache_seed, packer_top1=use_packer_top1, cfg=visual_cfg)
        rec = runner.run_profile_case(row, profile=a.profile, build_cp_request=build_cp, metadata_index=meta, p1_queries_by_q=(p1 or None),
                                      planner_preset=a.planner_preset, config_fingerprint=eff['fingerprint'],
                                      planner_repair=a.planner_repair, p1_receipts=p1_receipts, verifier=use_verifier, source_local=use_source_local, slot_verifier=use_slot)
        print(row['id'], rec['status'], rec['prediction'].get('answer_value'))
    print(json.dumps(runner.ledger.summary()))
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)
    b = sub.add_parser('build'); b.add_argument('--input', required=True); b.add_argument('--out', required=True)
    c = sub.add_parser('assemble-input', help='Validate rows + visual outputs (+ optional saved P0 queries) into run input')
    c.add_argument('--rows', required=True); c.add_argument('--visual-outputs', required=True); c.add_argument('--out', required=True)
    c.add_argument('--p1-receipts', help='Saved P1 planner receipts JSONL; stored as p1_queries_by_q for the guarded repair')
    c.add_argument('--p0-queries', help='JSON {qid:[queries]}; required only for the zero-inference build command')
    b.add_argument('--rafr-cache-seed', help='Existing RAFR/V6 cache dir (a1_e0_receipts/vl_reranker/images) copied into the run-local cache')
    r = sub.add_parser('run'); r.add_argument('--profile', choices=['frozen_cp', 'candidate_v2'], required=True)
    r.add_argument('--input', required=True); r.add_argument('--out', required=True)
    r.add_argument('--cap-usd', required=True); r.add_argument('--existing-reservation-usd', default='0')
    r.add_argument('--visual', choices=['auto', 'off'], default='auto', help="auto = production (conditional RAFR visual evidence); off = text-only, drops the visual stage (not the full pipeline)")
    r.add_argument('--rafr-cache-seed', help='Existing RAFR/V6 cache dir copied into each build\'s run-local cache'); r.add_argument('--planner-preset', choices=['P0', 'P1'], default='P0', help='P0 = historical baseline (default); P1 = opt-in EXPERIMENTAL reasoning-disabled planner challenger'); r.add_argument('--planner-repair', choices=['historical', 'live_p1'], default=None, help='default per profile from the registry (frozen_cp: historical; candidate_v2: live_p1). historical = saved P1 receipts or deterministic fallback; live_p1 = conditional live P1 candidate (<=1 budgeted call per repair-eligible question)'); r.add_argument('--historical-p1-receipts', help='live_p1 only: saved P1 receipts JSONL, reused only when authenticated (question, config hash, effective request)'); r.add_argument('--verifier', choices=['on', 'off'], default=None, help='deterministic contrastive verifier (candidate_v2 only); default per profile from the registry'); r.add_argument('--packer-top1', choices=['on', 'off'], default=None, help='Packer V2 query top-1 admission (candidate_v2 only); default per profile from the registry'); r.add_argument('--source-local', choices=['on', 'off'], default=None, help='source-local query recovery (candidate_v2 only); default per profile from the registry'); r.add_argument('--slot-verifier', choices=['on', 'off'], default=None, help='answer-slot boundary verifier (candidate_v2 only, opt-in); default per profile from the registry'); r.add_argument('--live', action='store_true'); r.add_argument('--i-authorize-paid-calls', action='store_true')
    a = ap.parse_args(argv)
    if a.cmd == 'assemble-input':
        out = assemble_input(json.loads(Path(a.rows).read_text()), json.loads(Path(a.p0_queries).read_text()) if a.p0_queries else {},
                             json.loads(Path(a.visual_outputs).read_text()),
                             load_p1_queries(a.p1_receipts) if a.p1_receipts else None)
        Path(a.out).write_text(json.dumps(out, indent=1, ensure_ascii=False) + '\n')
        print(f"wrote {a.out}: {len(out['rows'])} rows, {sum(1 for v in out['visual_receipts_by_q'].values() if v)} with V1 evidence")
        return 0
    if a.cmd == 'build':
        recs = build(json.loads(Path(a.input).read_text()), Path(a.out), rafr_cache_seed=a.rafr_cache_seed)
        print(json.dumps([{k: r['receipt'].get(k) for k in ('final_request_sha256', 'final_wire_bytes')} | {'qid': r['question_id']} for r in recs], indent=1))
        return 0
    return run(a)


if __name__ == '__main__':
    raise SystemExit(main())
