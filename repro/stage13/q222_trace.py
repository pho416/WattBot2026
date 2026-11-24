"""Write Q222_RANKING_TRACE.json from LEXICAL_AUDIT.json, LEXICAL_RANKING_ABLATION.csv and R_RESULTS.jsonl."""
from __future__ import annotations

import csv
import json
from pathlib import Path
import sys

TARGET = 'gao2025:sec21:p44:s275'


def main(out):
    out = Path(out)
    audit = json.loads((out / 'LEXICAL_AUDIT.json').read_text(encoding='utf-8'))
    lex = [r for r in csv.DictReader((out / 'LEXICAL_RANKING_ABLATION.csv').open(encoding='utf-8')) if r['question_id'] == 'q222']
    builds = [json.loads(l) for l in (out / 'R_RESULTS.jsonl').read_text(encoding='utf-8').splitlines() if l]
    builds = [b for b in builds if b['question_id'] == 'q222']
    trace = {
        'schema': 'wattbot-stage13-q222-ranking-trace-v1', 'target_node': TARGET,
        'target_description': 'gao2025 table node (121 tokens) containing both Gemma2 and BLOOM training-emission rows',
        'per_query_fts5_decomposition': audit['q222_term_trace'],
        'corpus_length_stats': audit['node_length_stats'],
        'lexical_variants': [{k: r[k] for k in ('variant', 'best_single_query_rank', 'first_judged_rank_rrf_agg_top96',
                                                 'judged_in_raw_top16', 'judged_in_raw_top32', 'judged_in_raw_top64')} for r in lex],
        'end_to_end_builds': [{k: b[k] for k in ('config', 'depth', 'judged_in_dense', 'judged_in_union_candidates', 'judged_selected',
                                                 'judged_text_in_request', 'groups_covered_in_request', 'groups_total',
                                                 'wire_bytes', 'supplemental_request_bytes', 'request_sha256',
                                                 'matches_native_frozen_bd_c2')} for b in builds],
        'explanation': [
            'Dense (Jina top-16) never retrieves the target, so only the lexical sidecar can admit it.',
            'FTS5 bm25 (k1=1.2, b=0.75) divides term weight by a length factor of 3.17 for this 121-token node vs '
            'avgdl 31.1; 13-20-token sentences matching generic terms (reported, times, than, training) outscore it: '
            'SQLite rank 35/38/71 on the three planner queries, outside the per-query top-16.',
            'Once admitted (depth 64/96 or BM25L at depth 16) the overlap-sorted bounded selection picks it and its '
            'text reaches the final request with the supplemental budget unchanged (~20,000 B).',
        ],
        'evidence_level': 'diagnostic-case improvement (both R2 and L1); neither validated independently '
                          '(see TABLE_RETRIEVAL_VALIDATION.md)',
    }
    (out / 'Q222_RANKING_TRACE.json').write_text(json.dumps(trace, indent=1, ensure_ascii=False) + '\n', encoding='utf-8')
    print({b['config']: (bool(b['judged_text_in_request']), b['wire_bytes']) for b in builds})


if __name__ == '__main__':
    main(sys.argv[1])
