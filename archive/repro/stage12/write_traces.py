"""Recompute and write the Stage 12 failure traces (offline; reads labels only for diagnostic presence checks)."""
from __future__ import annotations

import gzip
import json
from pathlib import Path
import re
import sqlite3
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from wattbot.common import file_hash  # noqa: E402
from wattbot.retrieval.dense_preserving import fts5_or_query  # noqa: E402

R = ROOT / 'outputs/research'
NATIVE = R / 'native_a_vs_bd_c2_failure_eval/a_vs_bd_c2_2aeaacdc_916e0bcb'
FTS = R / 'stage8d_hybrid_evidence/offline_run_20261121_v13/authenticated_kohaku_nodes_fts5.sqlite'


def read(p):
    return json.loads(Path(p).read_text(encoding='utf-8-sig'))


def norm(t):
    return re.sub(r'\s+', ' ', t).casefold()


def ranks(db, queries, nodes):
    out = []
    for q in queries:
        rows = db.execute('SELECT node_id FROM node_fts WHERE node_fts MATCH ? ORDER BY bm25(node_fts), node_id',
                          (fts5_or_query(q),)).fetchall()
        rk = {n: i + 1 for i, (n,) in enumerate(rows)}
        out.append({'query': q, 'matching_nodes': len(rows), 'ranks': {n: rk.get(n) for n in nodes},
                    'sidecar_limit_per_query': 16})
    return out


def trace_line(qid):
    p = NATIVE / 'context_assembly/live' / qid / 'RETRIEVAL_AND_SELECTION_TRACE.jsonl'
    return json.loads(p.read_text(encoding='utf-8').splitlines()[0])


def main(out):
    out = Path(out)
    db = sqlite3.connect(f'file:{FTS.as_posix()}?mode=ro', uri=True)
    bodies = {(b['question_id'], b['arm']): b['body'] for b in
              map(json.loads, gzip.open(NATIVE / 'REQUEST_BODIES.jsonl.gz', 'rt', encoding='utf-8'))}
    man = {(r['question_id'], r['arm']): r for r in read(NATIVE / 'CANDIDATE_REQUEST_MANIFEST.json')['records']}
    bf = {r['question_id']: r for r in read(out / 'BF_DIAGNOSTIC.json')['records']}
    v1 = {(r['cohort'], r['question_id']): r for r in read(out / 'ablation_O_v1_df120/ABLATION_MECHANISM_RECEIPTS.json')}
    v2 = {(r['cohort'], r['question_id']): r for r in read(out / 'ablation_O_v2_df444/ABLATION_MECHANISM_RECEIPTS.json')}

    # ---------------- q222 table trace
    t222 = trace_line('q222')
    table_nodes = ['gao2025:sec21:p44:s275', 'gao2025:sec21:p44']
    node_text = db.execute('SELECT text FROM node_fts WHERE node_id=?', (table_nodes[0],)).fetchone()[0]
    union_ids = {a['node_id'] for a in t222['bounded_union_audit']['audit']}
    table = {
        'question_id': 'q222', 'diagnostic_only_known_source': 'gao2025 physical page 21, Table 1 (BLOOM 50.5 tCO2e; Gemma2 1,247.61 tCO2e)',
        'planner_queries': read(NATIVE / 'planner/q222.json')['queries'],
        'stages': [
            {'stage': 'PDF source', 'status': 'PRESENT', 'detail': 'Table 1 on physical page 21 of gao2025.pdf'},
            {'stage': 'parsed text (data/processed/parsed_documents.jsonl)', 'status': 'PRESENT',
             'detail': 'markdown table rows for BLOOM and Gemma2 on page index 20'},
            {'stage': 'canonical Kohaku index / authenticated FTS5 sidecar', 'status': 'PRESENT',
             'detail': 'single text node gao2025:sec21:p44:s275 (703 chars) holds the whole table incl. both rows; parent paragraph gao2025:sec21:p44',
             'node_contains_both_rows': all(s in norm(node_text) for s in ('bloom 176 july 2022 433.2 50.5a',
                                                                           'gemma2 not availableb august 2024 not availableb 1,247.61'))},
            {'stage': 'dense retrieval (A_native)', 'status': 'MISSED',
             'detail': 'no gao2025 node among the 26 dense matches', 'dense_node_ids': t222['dense_node_ids']},
            {'stage': 'lexical sidecar candidates (BM25 OR query, top 16 per query)', 'status': 'MISSED (EARLIEST FAILURE)',
             'ranks': ranks(db, read(NATIVE / 'planner/q222.json')['queries'], table_nodes),
             'cause': 'BM25 length normalisation ranks the long table node below short sentences matching common '
                      'question tokens; only 21 corpus nodes contain gemma2 yet the node ranks 35/38/71'},
            {'stage': 'hybrid union / bounded selection', 'status': 'NOT_A_CANDIDATE',
             'table_node_in_union_audit': bool(union_ids & set(table_nodes))},
            {'stage': 'Stage 8D raw table candidates (D_P) and Stage 8F verified relations (F_P)', 'status': 'NOT_ATTEMPTED',
             'detail': 'relevant_tables() only scans dense documents/pages (+/-2); gao2025 is not a dense document',
             'raw_table_candidates': t222['table_candidate_audit']},
            {'stage': 'final BD_C2 request', 'status': 'ABSENT',
             'gao2025_nodes_in_request': [n for n in man[('q222', 'BD_C2')]['node_ids'] if n.startswith('gao2025')],
             'table_row_in_request': '1,247.61' in bodies[('q222', 'BD_C2')]['messages'][1]['content']},
        ],
        'bf_reevaluation': {q: {'bf_identical_to_bd': r['bf_identical_to_bd'],
                                'bf_added_nodes': len(r['bf_additions_over_bd']),
                                'bf_added_bytes': sum(a['bytes'] for a in r['bf_additions_over_bd']),
                                'numeric_tokens_in_additions': sum(a['numeric_tokens'] for a in r['bf_additions_over_bd']),
                                'numeric_tokens_already_in_bd': sum(a['numeric_tokens_already_in_bd'] for a in r['bf_additions_over_bd']),
                                'wire_bytes': {k: v['wire_bytes'] for k, v in r['arms'].items()},
                                'bd_c2_matches_native_frozen': r['arms']['BD_C2']['matches_native_run_frozen'],
                                'table_candidates': r['table_candidate_audit']['raw_table_candidates'],
                                'structured_relations': r['table_candidate_audit']['structured_table_relations']}
                            for q, r in bf.items()},
        'mechanism_O': {'v1_df120_preregistered': v1[('cohort17', 'q222')]['O']['audit'].get('decision', 'CHANGED'),
                        'v1_anchors': v1[('cohort17', 'q222')]['O']['audit']['anchors'],
                        'v2_df444_post_diagnostic': [i['node_id'] for i in v2[('cohort17', 'q222')]['O']['inserted']]},
        'earliest_failure': 'LEXICAL_CANDIDATE_RECALL (rank 35-71 vs top-16 limit); dense recall also misses; not table extraction or structure',
    }
    (out / 'TABLE_FAILURE_TRACE.json').write_text(json.dumps(table, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')

    # ---------------- q220 operand trace
    t220 = trace_line('q220')
    u220 = norm(bodies[('q220', 'BD_C2')]['messages'][1]['content'])
    ua = norm(bodies[('q220', 'A')]['messages'][1]['content'])
    amazon = ['amazon2023:sec42:p92:s1206', 'amazon2023:sec42:p92', 'amazon2023:sec40:p88:s1162']
    union = {a['node_id']: {k: a[k] for k in ('candidate_rank', 'decision', 'reason', 'incremental_request_bytes')}
             for a in t220['bounded_union_audit']['audit'] if a['node_id'].startswith(('amazon2023', 'li2025b'))}
    preds = {json.loads(l)['arm']: json.loads(l) for l in (NATIVE / 'NATIVE_PREDICTIONS.jsonl').read_text(encoding='utf-8').splitlines()
             if json.loads(l)['question_id'] == 'q220'}
    operand = {
        'question_id': 'q220', 'diagnostic_only_known_operands': {'amazon2023': 'WUE 0.18 L/kWh (on-site)',
                                                                  'li2025b': 'U.S. average consumption 3.1 L/kWh (off-site generation)'},
        'planner_queries': read(NATIVE / 'planner/q220.json')['queries'],
        'stages': [
            {'stage': 'PDF / extracted text / index', 'status': 'PRESENT', 'nodes': amazon},
            {'stage': 'dense retrieval (A_native)', 'status': 'amazon2023 MISSED; li2025b 3.1 L/kWh RETRIEVED',
             'a_request_has_amazon_operand': 'wue to 0.18 liters of water per kilowatt-hour' in ua,
             'a_request_has_li2025b_operand': 'consumption are estimated at about 43.8 l/kwh [20] and 3.1 l/kwh' in ua},
            {'stage': 'lexical sidecar', 'status': 'RETRIEVED', 'ranks': ranks(db, read(NATIVE / 'planner/q220.json')['queries'], amazon)},
            {'stage': 'hybrid union / bounded selection', 'status': 'SELECTED', 'decisions': union},
            {'stage': 'C2', 'status': 'NOT_NEEDED (inserted nothing)'},
            {'stage': 'final BD_C2 request', 'status': 'BOTH OPERANDS PRESENT',
             'amazon_operand_in_request': 'wue to 0.18 liters of water per kilowatt-hour' in u220,
             'li2025b_operand_in_request': 'consumption are estimated at about 43.8 l/kwh [20] and 3.1 l/kwh' in u220,
             'competing_distractors_in_request': {'4.52 L/kWh': u220.count('4.52'), '4.35 L/kWh': u220.count('4.35')}},
            {'stage': 'native answer (paid run, archived)', 'status': 'OPERAND SELECTION FAILURE',
             'A': preds['A']['prediction']['submission']['answer_value'],
             'BD_C2': preds['BD_C2']['prediction']['submission']['answer_value'],
             'detail': 'both arms combined the shehabi2024 US averages (4.52 / 4.35) instead of the provider WUE + US generation intensity'},
        ],
        'correction_of_prior_report': 'failure_candidate_comparison/ROOT_CAUSE_REPORT.md stated the BD request lacked amazon2023 0.18 L/kWh; its quote-coverage probe missed the line-wrapped text. The exact frozen request contains it.',
        'earliest_failure': 'NATIVE OPERAND SELECTION / DISTRACTOR RESOLUTION (reasoning; out of Stage 12 scope). Not retrieval, candidate limits, C2 eligibility or packing.',
        'mechanisms_modified': 'none: no evidence-layer change is justified for q220',
    }
    (out / 'OPERAND_FAILURE_TRACE.json').write_text(json.dumps(operand, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')

    # ---------------- figure traces q565 / q511
    v = v1[('cohort17', 'q565')]['V']
    u511 = norm(bodies[('q511', 'BD_C2')]['messages'][1]['content'])
    figure = {
        'q565': {
            'source': {'document': 'xia2024', 'source_sha256': file_hash(ROOT / 'data/papers/xia2024.pdf'),
                       'figures': {'Fig. 4': 'physical page 4, caption "Execution time breakdown." (per-step stages: forward/backward/optimizer), vector',
                                   'Fig. 5': 'physical page 5, caption "Execution time breakdown in terms of different model layers.", vector'}},
            'localization': 'SUCCEEDED: xia2024 pages cited in BD_C2; collect_records found 5 VERIFIED panels',
            'extraction': 'SUCCEEDED (existing Stage 10B.2 vector extractor): Fig. 4 and Fig. 5 Mixtral panels VERIFIED',
            'selection_existing': {'decision': v['selection']['decision'], 'reason': v['selection']['reason'],
                                   'tied_support': [c['support'] for c in v['selection']['candidates']]},
            'earliest_failure': 'SELECTION (semantic scope tie) + REPRESENTATION (render_record omitted the distinguishing caption)',
            'stage12_V': {'policy': v['policy'], 'inserted': v.get('inserted'), 'growth_bytes': v.get('growth_bytes'),
                          'note': 'both scoped records inserted; neither preferred; no value asserted as the answer'},
        },
        'q511': {
            'source': {'document': 'patterson2021', 'figure': 'Fig. 4 (physical page 9), reproduction of So et al. Fig. 4',
                       'representation': 'RASTER (embedded 661x556 PNG); no vector drawing paths for the plot'},
            'localization': 'SUCCEEDED: in-text reference (sec8:p18:s212) and caption paragraph (sec9:p20) are in A and BD_C2',
            'text_evidence_in_request': {'caption_red_arrows_higher_accuracy': 'evolved transformer can achieve higher accuracy at less cost' in u511,
                                         'converges_to_same_accuracy': 'converges to the same accuracy' in u511},
            'text_sufficiency': 'PARTIAL: text states equal/higher ET accuracy at highlighted sizes; whether Transformer eventually overtakes is visible only in the plot',
            'extraction': 'NOT SUPPORTED: vector extractor returns no record for a raster image; no local OCR / chart model installed',
            'earliest_failure': 'REPRESENTATION (raster line chart) followed by native reasoning on partial text',
            'stage12_V': 'no insertion (correct fail-closed)',
        },
    }
    (out / 'FIGURE_FAILURE_TRACE.json').write_text(json.dumps(figure, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    print('traces written')


if __name__ == '__main__':
    main(sys.argv[1])
