"""User-facing wrapper around the frozen ``candidate_v2`` production pipeline.

    python -m wattbot ask --check
    python -m wattbot ask --question "..." [--unit kWh] --budget-usd 0.10 --yes-spend
    python -m wattbot ask --id q003 --budget-usd 0.05 --yes-spend
    python -m wattbot ask --ids q003,q009 | --file questions.csv|json | --all  --budget-usd B --yes-spend [--out DIR]
    add --dry-run to prepare everything and print the exact commands WITHOUT any API call.

This module implements no retrieval or generation. It prepares the per-question input files and runs, one process per
question and sharing one run directory/ledger, the existing command ``python -m wattbot cp run --profile candidate_v2``
(the same loop ``repro.cp_runtime.submission`` uses), then formats the checkpoint records.

Visual modes: ``--visual auto`` (default) is the production pipeline with conditional RAFR visual evidence (needs the optional
GPU/VLM runtime; refuses to start if it is missing). ``--visual off`` is TEXT-ONLY: the visual stage is removed and every
output is labelled as such. Visual evidence is never fabricated; no visual receipts are accepted from the user.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import subprocess
import sys
import time
from decimal import Decimal, InvalidOperation
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MAX_RESERVATION = Decimal('0.041845')      # same constant as repro.cp_runtime.submission
MAX_QUESTION_CHARS = 2000
KOHAKU_COMMIT = 'f3d27c8d24616b75508795766355632640979e5b'


class UserError(Exception):
    """Invalid user input or missing prerequisite; printed without a traceback."""


# ---------------------------------------------------------------- assets
def asset_checklist(root: Path = ROOT) -> list[tuple[str, Path, bool, str]]:
    """(name, path, required, how-to-fix). Required = needed for any live run."""
    k = root / 'outputs/research/backbone_duel_20261114/kohaku_index'
    return [
        ('corpus metadata', root / 'data/raw/metadata.csv', True, 'copy frozen/corpus/metadata.csv to data/raw/'),
        ('test questions (Kaggle)', root / 'data/raw/test_Q.csv', False, 'download from Kaggle into data/raw/ (needed for --id/--ids/--all)'),
        ('source PDFs', root / 'data/papers', True, 'scripts/prepare_corpus.sh'),
        ('parsed corpus', root / 'data/processed/parse_manifest.json', True, 'scripts/prepare_corpus.sh'),
        ('BM25 chunks', root / 'indexes/bm25/chunks.jsonl', True, 'scripts/prepare_corpus.sh'),
        ('KohakuRAG source (pinned)', root / 'outputs/research/linux_migration_20261115/upstream/kohaku/src', True, 'scripts/setup_env.sh'),
        ('Jina embedding snapshot', root / 'data/phase2/models/hf_native', True, 'scripts/prepare_models.sh'),
        ('native Kohaku index', k / 'native.db', True, 'python scripts/build_indexes.py native  (UNVERIFIED rebuild)'),
        ('native index manifest', k / 'manifest.json', True, 'python scripts/build_indexes.py native  (UNVERIFIED rebuild)'),
        ('authenticated FTS5 sidecar', root / 'outputs/research/stage8d_hybrid_evidence/offline_run_20261121_v13/authenticated_kohaku_nodes_fts5.sqlite',
         True, 'python scripts/build_indexes.py sidecar  (UNVERIFIED rebuild)'),
    ]


def check_assets(root: Path = ROOT, need_questions: bool = False) -> list[str]:
    """Return the list of human-readable problems (empty = ready)."""
    problems = []
    for name, path, required, fix in asset_checklist(root):
        if name.startswith('test questions') and need_questions:
            required = True
        if required and not path.exists():
            problems.append(f'missing {name}: {path.relative_to(root)}  -> {fix}')
    return problems


def api_key() -> str | None:
    key = os.environ.get('OPENROUTER_API_KEY')
    if key:
        return key
    env_file = ROOT / '.env.openrouter'
    if env_file.is_file():
        for line in env_file.read_text(encoding='utf-8').splitlines():
            line = line.strip().removeprefix('export ').strip()
            if line.startswith('OPENROUTER_API_KEY='):
                return line.split('=', 1)[1].strip().strip('"\'') or None
    return None


def visual_runtime_problems() -> list[str]:
    """Cheap checks for the optional multimodal runtime (does not load a model)."""
    problems = []
    vlm_root = Path(os.environ.get('WATTBOT_VLM_ROOT', ROOT.parent / 'wattbot_external/vlm_runtime'))
    venv = Path(os.environ.get('WATTBOT_VLM_VENV') or vlm_root / 'venv-vlm')
    if not (venv / 'bin/python').exists():
        problems.append(f'visual venv not found at {venv}  -> scripts/setup_visual.sh')
    if not vlm_root.exists():
        problems.append(f'visual model weights not found at {vlm_root}  -> scripts/setup_visual.sh')
    try:
        out = subprocess.run(['nvidia-smi', '-L'], capture_output=True, text=True, timeout=20)
        if out.returncode != 0 or 'GPU' not in out.stdout:
            problems.append('no NVIDIA GPU visible (nvidia-smi)')
    except (OSError, subprocess.TimeoutExpired):
        problems.append('nvidia-smi unavailable: no GPU detected')
    return problems


# ---------------------------------------------------------------- questions
def _clean_unit(u) -> str:
    return (u or '').strip() or 'is_blank'


def _validate_row(row: dict) -> dict:
    q = (row.get('question') or '').strip()
    if not q:
        raise UserError(f"question {row.get('id')!r} is empty")
    if len(q) > MAX_QUESTION_CHARS:
        raise UserError(f"question {row.get('id')!r} is longer than {MAX_QUESTION_CHARS} characters")
    qid = (row.get('id') or '').strip()
    if not qid or any(c in qid for c in '/\\ ,'):
        raise UserError(f'invalid question id {qid!r} (no spaces, commas or slashes)')
    return {'id': qid, 'question': q, 'answer_unit': _clean_unit(row.get('answer_unit'))}


def load_dataset(root: Path = ROOT) -> dict[str, dict]:
    path = root / 'data/raw/test_Q.csv'
    if not path.is_file():
        raise UserError('data/raw/test_Q.csv not found: download the Kaggle WattBot2026 files into data/raw/')
    with path.open(encoding='utf-8-sig', newline='') as fh:
        return {r['id'].strip(): r for r in csv.DictReader(fh)}


def read_question_file(path: Path) -> list[dict]:
    if not path.is_file():
        raise UserError(f'file not found: {path}')
    try:
        if path.suffix.lower() == '.json':
            data = json.loads(path.read_text(encoding='utf-8'))
            if isinstance(data, dict):
                data = data.get('questions', data.get('rows'))
            if not isinstance(data, list):
                raise UserError('JSON must be a list of objects or {"questions": [...]}')
            raw = [{'id': (d.get('id') if isinstance(d, dict) else None), 'question': (d.get('question') if isinstance(d, dict) else d),
                    'answer_unit': d.get('answer_unit') if isinstance(d, dict) else None} for d in data]
        elif path.suffix.lower() == '.csv':
            with path.open(encoding='utf-8-sig', newline='') as fh:
                raw = list(csv.DictReader(fh))
            if raw and 'question' not in raw[0]:
                raise UserError("CSV needs a 'question' column (optional: 'id', 'answer_unit')")
        else:
            raise UserError('use a .csv or .json file')
    except json.JSONDecodeError as exc:
        raise UserError(f'invalid JSON in {path}: {exc}') from exc
    rows = []
    for i, r in enumerate(raw, 1):
        rows.append(_validate_row({'id': (r.get('id') or f'file-{i:03d}'), 'question': r.get('question'), 'answer_unit': r.get('answer_unit')}))
    return rows


def resolve_questions(a, root: Path = ROOT) -> list[dict]:
    chosen = [bool(a.question), bool(a.id), bool(a.ids), bool(a.file), bool(a.all)]
    if sum(chosen) != 1:
        raise UserError('give exactly one of --question, --id, --ids, --file, --all')
    if a.question:
        rows = [_validate_row({'id': 'adhoc-001', 'question': a.question, 'answer_unit': a.unit})]
    elif a.file:
        rows = read_question_file(Path(a.file))
    else:
        data = load_dataset(root)
        ids = list(data) if a.all else ([a.id] if a.id else [i.strip() for i in a.ids.split(',') if i.strip()])
        unknown = [i for i in ids if i not in data]
        if unknown:
            raise UserError(f'unknown question id(s): {", ".join(unknown[:10])}')
        rows = [_validate_row({'id': i, 'question': data[i]['question'], 'answer_unit': data[i].get('answer_unit')}) for i in ids]
    if not rows:
        raise UserError('no questions selected')
    ids = [r['id'] for r in rows]
    if len(ids) != len(set(ids)):
        raise UserError('duplicate question ids in the selection')
    return rows


def parse_budget(text) -> Decimal:
    try:
        b = Decimal(str(text))
    except (InvalidOperation, ValueError):
        raise UserError(f'invalid --budget-usd {text!r}') from None
    if not b.is_finite() or b <= 0:
        raise UserError('--budget-usd must be a positive number')
    return b


# ---------------------------------------------------------------- run
def prepare_inputs(rows: list[dict], out: Path) -> dict[str, Path]:
    (out / 'inputs').mkdir(parents=True, exist_ok=True)
    paths = {}
    for r in rows:
        p = out / 'inputs' / f"IN_{r['id']}.json"
        # empty visual receipt: the pipeline's own conditional RAFR stage supplies visual evidence when it runs; nothing is injected here
        p.write_text(json.dumps({'rows': [r], 'p0_queries_by_q': {}, 'visual_receipts_by_q': {r['id']: {}}, 'p1_queries_by_q': {}}, ensure_ascii=False))
        paths[r['id']] = p
    return paths


def build_command(input_path: Path, out: Path, ledger_cap: Decimal, visual: str, python: str = sys.executable) -> list[str]:
    cmd = [python, '-m', 'wattbot', 'cp', 'run', '--profile', 'candidate_v2', '--input', str(input_path), '--out', str(out / 'run'),
           '--cap-usd', str(ledger_cap), '--existing-reservation-usd', '0', '--visual', visual, '--live', '--i-authorize-paid-calls']
    return cmd


def read_records(out: Path) -> dict[str, dict]:
    ck = out / 'run' / 'mock_predictions.jsonl'
    if not ck.is_file():
        return {}
    recs = {}
    for line in ck.read_text(encoding='utf-8').splitlines():
        if line.strip():
            r = json.loads(line)
            recs[r['question_id']] = r
    return recs


def _find(obj, key):
    if isinstance(obj, dict):
        if key in obj:
            return obj[key]
        for v in obj.values():
            f = _find(v, key)
            if f is not None:
                return f
    elif isinstance(obj, list):
        for v in obj:
            f = _find(v, key)
            if f is not None:
                return f
    return None


def visual_status(record: dict, visual_mode: str) -> str:
    if visual_mode == 'off':
        return 'text-only (visual stage disabled)'
    rv = _find(record.get('receipt') or {}, 'rafr_visual')
    if not isinstance(rv, dict):
        return 'visual stage ran; no receipt found (cannot confirm use)'
    st, reason = rv.get('status'), rv.get('reason')
    if st == 'fallback' and reason:
        return f'NOT USED: visual stage fell back ({reason}); answer is text-only'
    if rv.get('selected_figure'):
        return 'figure evidence used'
    return f"visual stage status={st}" + (' (not triggered)' if rv.get('triggered') is False else '')


def format_record(record: dict, question: dict, meta: dict | None, visual_mode: str) -> str:
    pred = record.get('prediction') or {}
    refs = pred.get('ref_id')
    if isinstance(refs, str):
        refs = [x.strip() for x in refs.strip('[]').replace('"', '').replace("'", '').split(',') if x.strip()]
    lines = [f"[{question['id']}] {question['question']}",
             f"  answer      : {pred.get('answer_value', 'is_blank')}",
             f"  unit        : {pred.get('answer_unit') or question['answer_unit']}"]
    if refs:
        for ref in refs:
            title = ((meta or {}).get(ref) or {}).get('title')
            lines.append(f"  reference   : {ref}" + (f" - {title}" if title else ''))
    else:
        lines.append('  reference   : (none)')
    lines.append(f"  explanation : {pred.get('explanation', '')}")
    lines.append(f"  mode        : candidate_v2, {visual_status(record, visual_mode)}")
    return '\n'.join(lines)


def plan_budget(rows: list[dict], budget: Decimal) -> Decimal:
    """Ledger cap = budget + one maximum reservation (same rule as the submission runner): committed spend cannot exceed ``budget``."""
    return budget + MAX_RESERVATION


def run(a, root: Path = ROOT) -> int:
    rows = resolve_questions(a, root)
    visual = a.visual
    out = Path(a.out) if a.out else root / 'outputs/ask' / time.strftime('%Y%m%d-%H%M%S')
    if (out / 'run').exists() and not a.resume:
        raise UserError(f'{out} already has a run; choose a fresh --out or pass --resume')
    budget = parse_budget(a.budget_usd) if a.budget_usd is not None else None
    problems = check_assets(root, need_questions=bool(a.id or a.ids or a.all))
    if visual == 'auto':
        problems += visual_runtime_problems() if not a.dry_run else []
    if problems and not a.dry_run:
        raise UserError('cannot run:\n  ' + '\n  '.join(problems) +
                        ('\nFor a text-only run (no visual evidence) add --visual off.' if any('visual' in p or 'GPU' in p for p in problems) else ''))
    if budget is None:
        raise UserError('--budget-usd is required (explicit spending cap in USD)')
    cap = plan_budget(rows, budget)
    inputs = prepare_inputs(rows, out)
    print(f"{len(rows)} question(s); visual mode: {'TEXT-ONLY' if visual == 'off' else 'full multimodal'}; budget cap USD {budget}; output {out}")
    if a.dry_run:
        for qid, p in list(inputs.items())[:3]:
            print('would run:', ' '.join(build_command(p, out, cap, visual)))
        if len(inputs) > 3:
            print(f'... and {len(inputs) - 3} more')
        for pr in problems:
            print('NOTE (a live run would stop here):', pr)
        print('dry run: no API calls made.')
        return 0
    if not a.yes_spend:
        raise UserError('live inference spends money on OpenRouter: add --yes-spend to authorize up to the --budget-usd cap')
    key = api_key()
    if not key:
        raise UserError('OPENROUTER_API_KEY is not set (export it, or put it in .env.openrouter)')
    env = dict(os.environ, OPENROUTER_API_KEY=key, PYTHONPATH=str(root))
    env.setdefault('WATTBOT_VLM_ROOT', str(root.parent / 'wattbot_external/vlm_runtime'))
    (out / 'logs').mkdir(parents=True, exist_ok=True)
    done = set(read_records(out))
    for r in rows:
        if r['id'] in done:
            continue
        with (out / 'logs' / f"{r['id']}.txt").open('w') as log:
            rc = subprocess.run(build_command(inputs[r['id']], out, cap, visual), cwd=str(root), env=env, stdout=log, stderr=subprocess.STDOUT).returncode
        if rc != 0 or r['id'] not in read_records(out):
            print(f"STOPPED at {r['id']} (exit {rc}); see {out}/logs/{r['id']}.txt. No automatic retry. Completed answers are kept; use --resume.", file=sys.stderr)
            break
    recs = read_records(out)
    return finish(rows, recs, out, visual, root, a.json)


def finish(rows, recs, out: Path, visual: str, root: Path, as_json: bool) -> int:
    meta = None
    try:
        from repro.stage17.submit_pipeline import load_metadata_index
        meta = load_metadata_index()
    except Exception:           # formatting must not fail because of metadata
        meta = None
    results = []
    for r in rows:
        rec = recs.get(r['id'])
        if rec is None:
            continue
        pred = rec.get('prediction') or {}
        results.append({'id': r['id'], 'question': r['question'], 'answer_value': pred.get('answer_value'), 'answer_unit': pred.get('answer_unit'),
                        'ref_id': pred.get('ref_id'), 'explanation': pred.get('explanation'), 'pipeline': 'candidate_v2',
                        'visual': visual_status(rec, visual)})
    (out / 'answers.json').write_text(json.dumps(results, indent=1, ensure_ascii=False))
    if len(rows) <= 20 and not as_json:
        for r in rows:
            if r['id'] in recs:
                print(format_record(recs[r['id']], r, meta, visual) + '\n')
    elif as_json:
        print(json.dumps(results, indent=1, ensure_ascii=False))
    if recs:
        try:
            from repro.stage17.submit_pipeline import export_submission_csv
            export_submission_csv(out / 'run' / 'mock_predictions.jsonl', [r for r in rows if r['id'] in recs], out / 'answers.csv', metadata_index=meta, strict_cp=True)
        except Exception as exc:
            print(f'(CSV export skipped: {exc})', file=sys.stderr)
    print(f"{len(recs)}/{len(rows)} answered. Files: {out}/answers.json, answers.csv, run/ (ledger + raw checkpoint)")
    return 0 if len(recs) == len(rows) else 1


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog='wattbot ask', description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--check', action='store_true', help='report which assets/keys are present; no API call')
    ap.add_argument('--question', help='one natural-language question')
    ap.add_argument('--unit', help='expected answer unit for --question (e.g. kWh, tCO2e, is_blank); strongly affects numeric answers')
    ap.add_argument('--id', help='one dataset question id (data/raw/test_Q.csv)')
    ap.add_argument('--ids', help='comma-separated dataset question ids')
    ap.add_argument('--file', help='.csv (columns: question[,id,answer_unit]) or .json list of questions/objects')
    ap.add_argument('--all', action='store_true', help='all questions in data/raw/test_Q.csv (317)')
    ap.add_argument('--out', help='output directory (default outputs/ask/<timestamp>)')
    ap.add_argument('--budget-usd', help='REQUIRED explicit spending cap in USD')
    ap.add_argument('--visual', choices=['auto', 'off'], default='auto', help='auto = full multimodal pipeline (needs optional GPU/VLM runtime); off = text-only')
    ap.add_argument('--dry-run', action='store_true', help='prepare inputs and print commands; no API calls')
    ap.add_argument('--yes-spend', action='store_true', help='authorize paid OpenRouter calls up to --budget-usd')
    ap.add_argument('--resume', action='store_true', help='continue an existing --out run directory')
    ap.add_argument('--json', action='store_true', help='print results as JSON')
    return ap


def main(argv=None) -> int:
    a = build_parser().parse_args(argv)
    try:
        if a.check:
            problems = check_assets(ROOT, need_questions=True)
            for name, path, req, _ in asset_checklist(ROOT):
                print(f"{'ok     ' if path.exists() else ('MISSING' if req else 'absent ')} {name}: {path.relative_to(ROOT)}")
            print('OPENROUTER_API_KEY:', 'set' if api_key() else 'NOT SET')
            vp = visual_runtime_problems()
            print('visual runtime (optional):', 'ready' if not vp else '; '.join(vp))
            return 1 if problems else 0
        return run(a)
    except UserError as exc:
        print(f'error: {exc}', file=sys.stderr)
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
