"""Write REQUEST_CHANGE_MANIFEST.json and COMPLETION_RECEIPT.json for Stage 13 (offline; hashes only)."""
from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
PROTECTED = {
    'Score.py': ('Score.py', '73f3099ae1e680f71abddc5be8a6fd462c693ad021289acf3022f261c7edd5c4'),
    'production_candidate.json': ('configs/inference/candidate.json', '2b3271a52aa9f9b8d5c9823bce4b6a010c65cd019d3ebf5624ae2826c0a51724'),
    'pinned_stage8f_runner': ('repro/stage8f/native_multiarm_runner.py', '022cda2c1eb89bdbe1cd6d737f538886ca230f314a4852231a4d2329099ce3b1'),
    'canonical_kohaku_index': ('outputs/research/backbone_duel_20261114/kohaku_index/native.db', '3ce039bb8c166f3aa5c306135197d10b2b5dd277b651976801b20ff3e54edc14'),
    'bd_fts5_sidecar_readonly': ('outputs/research/stage8d_hybrid_evidence/offline_run_20261121_v13/authenticated_kohaku_nodes_fts5.sqlite', None),
}
DELIVERABLES = ['LITERATURE_AND_IMPLEMENTATION_REVIEW.md', 'RETRIEVAL_MECHANISM_AUDIT.md', 'Q222_RANKING_TRACE.json',
                'RETRIEVAL_DEPTH_ABLATION.csv', 'LEXICAL_RANKING_ABLATION.csv', 'TABLE_RETRIEVAL_VALIDATION.md',
                'RASTER_METHOD_COMPARISON.md', 'Q511_FIGURE_TRACE.json', 'RASTER_RESOURCE_FEASIBILITY.md',
                'RASTER_BENCHMARK_MANIFEST.json', 'RASTER_EXTRACTION_RESULTS.jsonl', 'INDEPENDENT_VALIDATION.md',
                'INTEGRATED_OFFLINE_ABLATION.csv', 'REQUEST_CHANGE_MANIFEST.json', 'IMPLEMENTATION_DECISIONS.md',
                'NATIVE_EVALUATION_READINESS.md', 'RASTER_CLASSIFICATION_SET.json', 'RASTER_VLM_RESULTS.jsonl',
                'RASTER_VLM_EVALUATION.json', 'NATIVE20_EVALUATION_MANIFEST.json']
SUPPORTING = ['EVAL_MANIFEST.json', 'LEXICAL_AUDIT.json', 'RETRIEVAL_SUMMARY.json', 'R_RESULTS.jsonl', 'RASTER_EVALUATION.json',
              'RASTER_INVENTORY.json', 'CACHE_VERIFY_cold_STATS.json', 'CACHE_VERIFY_warm_STATS.json',
              'CACHE_VERIFY_fill_STATS.json', 'INTEGRATED_RUN_STATS.json']


def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def change_manifest(out):
    rows = list(csv.DictReader((out / 'INTEGRATED_OFFLINE_ABLATION.csv').open(encoding='utf-8')))
    base = {r['question_id']: r for r in rows if r['arm'] == 'BD_C2'}
    status = {'BD_C2_V': 'PRESERVED_STAGE12_OPT_IN (changes only q565; native improvement not measured)',
              'BD_C2_R': 'NOT_PROPOSED (q222-only gain; 57/61 requests churned)',
              'BD_C2_R_V': 'NOT_PROPOSED (union of the above; no interaction)',
              'BD_C2_L (BM25L, rejected)': 'REJECTED (q469 regression)',
              'BD_C2_F': 'SELECTED RETRIEVAL CHALLENGER (BM25+BM25L RRF; q222 + q516 gained, 0 losses; native not measured)',
              'BD_C2_F_V': 'FINAL CANDIDATE ARCHITECTURE for native evaluation (BD_C2_F + Stage 12 figure ties)'}
    arms = {}
    for arm, st in status.items():
        ch = [{'question_id': r['question_id'], 'role': r['role'], 'bd_c2_sha256': base[r['question_id']]['request_sha256'],
               'variant_sha256': r['request_sha256'],
               'wire_bytes_delta': int(r['wire_bytes']) - int(base[r['question_id']]['wire_bytes']),
               'groups_covered': f"{r['groups_covered']}/{r['groups_total']}",
               'bd_c2_groups_covered': f"{base[r['question_id']]['groups_covered']}/{base[r['question_id']]['groups_total']}"}
              for r in rows if r['arm'] == arm and r['differs_from_BD_C2'] == 'True']
        arms[arm] = {'status': st, 'changed_requests': len(ch), 'questions': len(base), 'changes': ch}
    m = {'schema': 'wattbot-stage13-request-change-manifest-v1', 'baseline_arm': 'BD_C2 (pinned build, depth 16)',
         'arms': arms, 'raster_arms': 'none built: no raster method validated (RASTER_METHOD_COMPARISON.md)',
         'paid_evaluation_recommended': 'NATIVE20_EVALUATION_MANIFEST.json: BD_C2 vs BD_C2_V vs BD_C2_F_V (not executed)'}
    (out / 'REQUEST_CHANGE_MANIFEST.json').write_text(json.dumps(m, indent=1) + '\n', encoding='utf-8')
    return {k: v['changed_requests'] for k, v in arms.items()}


def receipt(out):
    prot = {}
    for name, (rel, expected) in PROTECTED.items():
        actual = sha(ROOT / rel)
        prot[name] = {'path': rel, 'sha256': actual, 'expected': expected, 'unchanged': expected is None or actual == expected}
    missing = [d for d in DELIVERABLES + ['COMPLETION_RECEIPT.json'] if d != 'COMPLETION_RECEIPT.json' and not (out / d).exists()]
    cv = {p: json.loads((out / f'CACHE_VERIFY_{p}_STATS.json').read_text())['checks'] | {'pass': json.loads((out / f'CACHE_VERIFY_{p}_STATS.json').read_text())['pass']}
          for p in ('cold', 'warm', 'fill')}
    r = {'schema': 'wattbot-stage13-completion-receipt-v1', 'stage': '13', 'output_dir': str(out.relative_to(ROOT)),
         'paid_provider_calls': 0, 'network_attempts_in_builders': 0, 'commits_or_staging': False,
         'production_changes': False, 'kaggle_submission': False, 'holdouts_used': False,
         'protected_artifacts': prot,
         'deliverables': {d: sha(out / d) for d in DELIVERABLES if (out / d).exists()}, 'missing_deliverables': missing,
         'supporting': {d: sha(out / d) for d in SUPPORTING if (out / d).exists()},
         'code': {str(p.relative_to(ROOT)): sha(p) for p in sorted((ROOT / 'repro/stage13').glob('*.py'))},
         'tests': {t: sha(ROOT / 'tests' / t) for t in ('test_stage13_mechanisms.py', 'test_stage13_extraction_cache.py')},
         'external_assets': {'deplot': json.loads(Path('E:/GPU154_Export/stage13_model_cache/DEPLOT_PIN.json').read_text())['revision'],
                             'smolvlm_500m_instruct': json.loads(Path('E:/GPU154_Export/stage13_model_cache/SMOLVLM_PIN.json').read_text())['revision'],
                             'extraction_cache_root': 'E:/GPU154_Export/stage13_extraction_cache'},
         'extraction_cache_verification': cv,
         'all_protected_unchanged': all(v['unchanged'] for v in prot.values())}
    (out / 'COMPLETION_RECEIPT.json').write_text(json.dumps(r, indent=1) + '\n', encoding='utf-8')
    return r['all_protected_unchanged'], missing


if __name__ == '__main__':
    out = Path(sys.argv[1]).resolve()
    if sys.argv[2:] == ['manifest']:
        print(change_manifest(out))
    else:
        print(receipt(out))
