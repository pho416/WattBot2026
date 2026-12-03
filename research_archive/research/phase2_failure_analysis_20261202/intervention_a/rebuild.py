"""Offline (zero-inference) build of the 119 exposed questions with the packer rule off (baseline) or on (variant).
Production configuration is unchanged; the variant differs ONLY by query_top1_admission=True passed to the packer."""
import json, sys, functools
from pathlib import Path
variant, out = sys.argv[1] == 'on', Path(sys.argv[2])
A = Path('outputs/research/phase2_failure_analysis_20261202/intervention_a')
inp = json.load(open(A / 'IN_119.json'))
if len(sys.argv) > 3: keep = set(sys.argv[3].split(',')); inp['rows'] = [r for r in inp['rows'] if r['id'] in keep]
by_queries = {tuple(inp['p0_queries_by_q'][r['id']]): r['id'] for r in inp['rows']}
assert len(by_queries) == len(inp['rows'])
import repro.stage17.submit_pipeline as s17
from repro.stage16.fusion_packer_v2 import query_top1_hits
under = s17.fusion_preserving_select_and_pack_v2
obs = Path(str(out) + '_obs'); obs.mkdir(parents=True, exist_ok=True); rec_path = obs / 'PACKER_OBS.jsonl'; rec_path.write_text('')
def observed(dense, candidates, queries, **kw):
    sel, rec = under(dense, candidates, queries, **kw, **({'query_top1_admission': True} if variant else {}))
    qid = by_queries.get(tuple(queries))
    with rec_path.open('a') as fh:
        fh.write(json.dumps({'qid': qid, 'queries': list(queries), 'top1_hits': query_top1_hits(kw['rank_tracker']),
                             'dense_ids': [x.node_id for x in dense], 'candidate_ids': [x.node_id for x in candidates],
                             'selected_ids': [x.node_id for x in sel], 'supplemental_byte_budget': rec['supplemental_byte_budget'],
                             'supplemental_request_bytes': rec['supplemental_request_bytes'], 'included_count': rec['included_count'],
                             'span_limit': rec['supplemental_span_limit'], 'audit': rec['audit']}, default=str) + '\n')
    return sel, rec
s17.fusion_preserving_select_and_pack_v2 = observed          # frozen_b5_config wraps this (post-pack protected expansion unchanged)
from repro.cp_runtime.run_profile import build
recs = build(inp, out, rafr_cache_seed='outputs/research/stage18_rafr_reconciliation_20261127/v6_live_cache')
json.dump({r['question_id']: {'final_request_sha256': r['receipt']['final_request_sha256'], 'cp_request_sha256': r['receipt']['cp']['request_sha256'],
           'wire_bytes': r['receipt']['final_wire_bytes'], 'recovery': r['receipt']['cp'].get('recovery'),
           'd_p_node_ids': r['lineage']['d_p_node_ids'], 'packed_supplemental': r['lineage']['packed_supplemental_node_ids'],
           'selected_supplemental': r['lineage']['selected_supplemental_node_ids']} for r in recs}, open(obs / 'BUILD_SUMMARY.json', 'w'))
print('DONE', 'variant' if variant else 'baseline', len(recs))
