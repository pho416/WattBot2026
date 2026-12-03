"""Trace decisive nodes through the lineage of byte-identical offline rebuilds (q011, q281, q083)."""
import json, re, sys
T = 'outputs/research/phase2_failure_analysis_20261202/trace/'
TARGETS = {'q281': ['dodge2022:sec10:p12:s210', 'dodge2022:sec10:p12'],
           'q011': ['luccioni2024:sec10:p14:s194', 'luccioni2024:sec10:p14:s191', 'luccioni2024:sec10:p14'],
           'q083': ['patterson2021:sec7:p13:s169', 'patterson2021:sec7:p13', 'patterson2021:sec6:p12:s161', 'patterson2021:sec6:p12']}
def pos(lst, n):
    return (lst.index(n) + 1) if n in lst else None
out = {}
for q, nodes in TARGETS.items():
    r = json.loads(open(T + f'build_{q}/checkpoint_validate_dry_run.jsonl').readline()); L = r['lineage']
    user = r['final_request']['messages'][-1]['content'] if 'final_request' in r else ''
    print('=' * 80, q, '| counts', L['counts'], '| omitted', L['packer_omitted_reason_counts'])
    print('   recovery:', json.dumps(r['receipt']['cp'].get('recovery'))[:600])
    for n in nodes:
        row = {'lexical_rank_per_query': [pos(x['hit_node_ids'], n) for x in L['lexical']['per_query']],
               'fused_rank': pos(L['lexical']['fused_node_ids'], n), 'n_fused': len(L['lexical']['fused_node_ids']),
               'dense_baseline_rank': pos(L['dense_baseline_node_ids'], n), 'packer_candidate_rank': pos(L['packer_candidate_node_ids'], n),
               'selected_supplemental': pos(L['selected_supplemental_node_ids'], n), 'packed_supplemental': pos(L['packed_supplemental_node_ids'], n),
               'd_p_rank': pos(L['d_p_node_ids'], n), 'in_locators': n in L['node_locators']}
        out.setdefault(q, {})[n] = row
        print('  ', n, row)
    # same-doc nodes in final D_P (what the model saw from that source)
    doc = nodes[0].split(':')[0]
    print('   same-doc nodes in D_P:', [x for x in L['d_p_node_ids'] if x.startswith(doc + ':')])
    print('   same-doc selected supplemental:', [x for x in L['selected_supplemental_node_ids'] if x.startswith(doc + ':')])
json.dump(out, open(T + 'NODE_TRACE.json', 'w'), indent=1)
