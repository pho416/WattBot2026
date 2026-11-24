"""Aggregate R_RESULTS.jsonl (configs R0-R3 depth, L1 BM25L) into RETRIEVAL_DEPTH_ABLATION.csv + RETRIEVAL_SUMMARY.json.

Changed supplements vs R0 are classified mechanically: JUDGED (an answer node), GOLD_DOC (other node of a gold
document), OFF_GOLD_DOC (potential distractor). Questions without node judgments only use document recall.
"""
from __future__ import annotations

import csv
import json
from pathlib import Path
import statistics as st
import sys

OUT_OF_SCOPE = {'q220', 'q519', 'q578', 'q216', 'q482'}  # Stage 13 brief: not targeted; reported, excluded from headline


def main(out):
    out = Path(out)
    man = {q['question_id']: q for q in json.loads((out / 'EVAL_MANIFEST.json').read_text(encoding='utf-8'))['questions']}
    recs = {}
    for l in (out / 'R_RESULTS.jsonl').read_text(encoding='utf-8').splitlines():
        if l:
            r = json.loads(l)
            recs[(r['question_id'], r['config'])] = r
    configs = sorted({c for _, c in recs}, key=lambda c: (c[0] != 'R', c))
    rows = []
    for (qid, cfg), r in sorted(recs.items()):
        base = recs.get((qid, 'R0'))
        gold = set(man[qid]['gold_documents'])
        judged = set(r['judged_nodes'])
        added = sorted(set(r['supplements']) - set(base['supplements'])) if base else []
        removed = sorted(set(base['supplements']) - set(r['supplements'])) if base else []
        cls = lambda n: 'JUDGED' if n in judged else ('GOLD_DOC' if n.split(':')[0] in gold else 'OFF_GOLD_DOC')  # noqa: E731
        rows.append({
            'question_id': qid, 'config': cfg, 'role': r['role'], 'out_of_scope': qid in OUT_OF_SCOPE,
            'table_evidence': r['table_evidence'], 'judgment_method': r['judgment_method'], 'judged': bool(judged),
            'judged_in_dense': bool(r['judged_in_dense']), 'judged_in_union': bool(r['judged_in_union_candidates']),
            'judged_selected': bool(r['judged_selected']), 'judged_in_request': bool(r['judged_text_in_request']),
            'groups_covered': r['groups_covered_in_request'], 'groups_total': r['groups_total'],
            'all_groups_covered': r['groups_total'] > 0 and r['groups_covered_in_request'] == r['groups_total'],
            'gold_doc_in_request': bool(r['gold_docs_in_request']), 'lexical_candidates': r['lexical_candidates'],
            'supplements': len(r['supplements']), 'supplements_added_vs_R0': len(added), 'supplements_removed_vs_R0': len(removed),
            'added_judged': sum(cls(n) == 'JUDGED' for n in added), 'added_gold_doc': sum(cls(n) == 'GOLD_DOC' for n in added),
            'added_off_gold_doc': sum(cls(n) == 'OFF_GOLD_DOC' for n in added),
            'removed_judged': sum(n in judged for n in removed),
            'request_changed_vs_R0': bool(base) and r['request_sha256'] != base['request_sha256'],
            'wire_bytes': r['wire_bytes'], 'supplemental_request_bytes': r['supplemental_request_bytes'],
            'matches_native_frozen_bd_c2': r['matches_native_frozen_bd_c2'], 'build_seconds': r['build_seconds'],
            'added_nodes': ' '.join(added), 'removed_nodes': ' '.join(removed)})
    with (out / 'RETRIEVAL_DEPTH_ABLATION.csv').open('w', encoding='utf-8', newline='') as h:
        w = csv.DictWriter(h, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    complete = {q for q in man if all((q, c) in recs for c in configs)}
    summary = {'configs': configs, 'questions_complete_all_configs': len(complete)}
    subsets = {'diagnostic': lambda q: man[q]['role'] == 'diagnostic',
               'controls': lambda q: man[q]['role'] == 'regression_control',
               'independent_in_scope': lambda q: man[q]['role'] == 'independent' and q not in OUT_OF_SCOPE,
               'independent_out_of_scope': lambda q: man[q]['role'] == 'independent' and q in OUT_OF_SCOPE}
    for name, cond in subsets.items():
        qs = sorted(q for q in complete if cond(q))
        js = [q for q in qs if man[q]['answer_node_groups']]
        for cfg in configs:
            R = [next(x for x in rows if x['question_id'] == q and x['config'] == cfg) for q in qs]
            J = [x for x in R if x['judged']]
            b0 = {x['question_id']: x for x in rows if x['config'] == 'R0'}
            summary.setdefault(name, {})[cfg] = {
                'n': len(qs), 'n_judged': len(js),
                **{k: sum(x[k] for x in J) for k in ('judged_in_dense', 'judged_in_union', 'judged_selected', 'judged_in_request', 'all_groups_covered')},
                'gold_doc_in_request': sum(x['gold_doc_in_request'] for x in R),
                'requests_changed_vs_R0': sum(x['request_changed_vs_R0'] for x in R),
                'gained_judged_in_request': sorted(x['question_id'] for x in J if x['judged_in_request'] and not b0[x['question_id']]['judged_in_request']),
                'lost_judged_in_request': sorted(x['question_id'] for x in J if not x['judged_in_request'] and b0[x['question_id']]['judged_in_request']),
                'gained_all_groups': sorted(x['question_id'] for x in J if x['all_groups_covered'] and not b0[x['question_id']]['all_groups_covered']),
                'lost_all_groups': sorted(x['question_id'] for x in J if not x['all_groups_covered'] and b0[x['question_id']]['all_groups_covered']),
                'lost_gold_doc': sorted(x['question_id'] for x in R if not x['gold_doc_in_request'] and b0[x['question_id']]['gold_doc_in_request']),
                'supplements_added': sum(x['supplements_added_vs_R0'] for x in R),
                'added_judged': sum(x['added_judged'] for x in R), 'added_gold_doc': sum(x['added_gold_doc'] for x in R),
                'added_off_gold_doc': sum(x['added_off_gold_doc'] for x in R), 'removed_judged': sum(x['removed_judged'] for x in R),
                'median_wire_bytes': st.median(x['wire_bytes'] for x in R) if R else None,
                'max_supplemental_bytes': max((x['supplemental_request_bytes'] for x in R), default=None),
                'median_build_seconds': st.median(x['build_seconds'] for x in R) if R else None}
    summary['R0_reproduces_native_frozen'] = {
        'checked': sum(r['matches_native_frozen_bd_c2'] is not None for (q, c), r in recs.items() if c == 'R0'),
        'matched': sum(r['matches_native_frozen_bd_c2'] is True for (q, c), r in recs.items() if c == 'R0')}
    (out / 'RETRIEVAL_SUMMARY.json').write_text(json.dumps(summary, indent=1) + '\n', encoding='utf-8')
    print(json.dumps(summary, indent=1))


if __name__ == '__main__':
    main(sys.argv[1])
