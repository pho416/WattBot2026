"""Construct validated A/B/C counterfactuals + lineage, coverage and cache reports. Offline only."""
import collections, gzip, json, math, os, re, statistics, sys
from pathlib import Path

O = Path(__file__).resolve().parent
sys.path.insert(0, str(O))
import builder as B
from builder import R, digest, sha, _parse_main
from tokenizers import Tokenizer

P = R / 'outputs/research'
TOK = Tokenizer.from_file(str(R.parent / 'wattbot_external/runtime/m1_scn_tokenizer/m1_scn_tokenizer.json'))
frozen = {r['question_id']: r for r in map(json.loads, gzip.open(
    P / 'cp_full60_stability_prep_20261128/FROZEN_60_PINNED_REQUESTS.jsonl.gz', 'rt'))}
sig = json.load(open(P / 'qwen_continuous_signal_audit_20261129/CONTINUOUS_SIGNAL_RESULTS.json'))['contexts']

# Fixed seeds, 1-based original occurrences. Source: existing role/annotation store in
# CONTINUOUS_SIGNAL_RESULTS.json (roles 'O'/'S', gold-assisted => mechanism diagnostic only),
# except q025 S1 (Luccioni 1, direct claim per TARGETED_PROMOTION_REPORT.md) and q025 S2
# (Wu 15, role 'C' competitor => unnecessary-promotion control).
SEEDS = {
    'q029': {'S1': ([3, 60, 99], 'roles O: AWS WUE short, Li prose short, Li structured table')},
    'q004': {'S1': ([1, 39], 'roles S (direct 40x sentence) and O (Strubell NAS table-bearing block)')},
    'q025': {'S1': ([1], 'Luccioni direct PPA claim (prior report; not in role store)'),
             'S2': ([15], 'Wu competitor, role C: unnecessary-promotion control')},
    'q052': {'S1': ([10], 'role S short prose mean 2.9 (parent contextualization test)'),
             'S2': ([6, 10], 'roles S long+short')},
    'q009': {'S1': ([1, 32], 'roles O: GPT-3 1.29 GWh, jegham 1,287 MWh')},
    'q176': {},   # no existing authenticated annotation -> ineligible, reported
}

out, metrics, lineage, seen = [], [], [], {}
for q, sets in SEEDS.items():
    if not sets:
        lineage.append({'question_id': q, 'eligible': False, 'reason': 'no existing independently authenticated evidence annotation to use as fixed seed'})
        continue
    base = frozen[q]['request']
    assert digest(base) == frozen[q]['canonical_sha256']
    msg = base['messages'][1]['content']
    a, b, c, pre, blocks, gaps = _parse_main(msg)
    n = len(blocks)
    rel = B.wire_literal_relations(blocks)
    for name, (seeds1, why) in sets.items():
        seeds = [s - 1 for s in seeds1]
        arms = {'A': (base, {'enabled': False, 'changed': False, 'units': [], 'order_1based': list(range(1, n + 1))})}
        for arm, ctx in (('B', False), ('C', True)):
            arms[arm] = B.build_arm(base, seeds, contextualize=ctx)
        # default-off equivalence: disabled builder returns the identical object
        assert B.build_arm(base, seeds, contextualize=True, enabled=False)[0] is base
        d = {k: digest(v[0]) for k, v in arms.items()}
        rec = {'question_id': q, 'seed_set': name, 'seeds_1based': seeds1, 'seed_basis': why,
               'canonical': d, 'B_equals_C_byte_identical': d['B'] == d['C'],
               'B_equals_A': d['B'] == d['A'], 'C_equals_A': d['C'] == d['A'],
               'seed_relations': [{'seed': s + 1, 'status': rel[s]['status'], 'is_table_grid': B.TABLE_MARK in blocks[s],
                                   'parent_1based': [p + 1 for p in rel[s]['parents']], 'duplicates_1based': [p + 1 for p in rel[s]['duplicates']],
                                   'relation_tier': 'wire_literal_byte_containment (not producer-authenticated)'} for s in seeds],
               'arms': {}}
        for arm, (body, rep) in arms.items():
            if rep.get('fail_closed'):
                rec['arms'][arm] = {'fail_closed': rep['fail_closed']}; continue
            new = body['messages'][1]['content']
            aa, bb, cc, pp, bs, gs = _parse_main(new)
            assert (aa, bb, cc) == (a, b, c) and pp == pre and gs == gaps and len(new) == len(msg)
            assert msg[:a] == new[:a] and msg[b:] == new[bb:]
            assert collections.Counter(bs) == collections.Counter(blocks)
            assert {k: v for k, v in body.items() if k != 'messages'} == {k: v for k, v in base.items() if k != 'messages'}
            assert body['messages'][0] == base['messages'][0]
            wire = json.dumps(body, ensure_ascii=False).encode()
            assert len(wire) < B.MAX_WIRE_BYTES
            est = sum(len(TOK.encode(m['content'], add_special_tokens=False).ids) for m in body['messages'])
            assert est + 8192 < 1048576
            order = B.occurrence_order(blocks, bs)
            pos = {i: j for j, i in enumerate(order)}
            move, lens = B.movement(blocks, order)
            den = sum(lens) ** 2
            tokstart, acc = {}, 0
            for i in order:
                tokstart[i] = acc; acc += lens[i]
            def tokdist(i, j): return abs(tokstart[i] - tokstart[j])
            prox = [{'seed': s + 1, 'parent': rel[s]['parents'][0] + 1,
                     'block_gap': abs(pos[s] - pos[rel[s]['parents'][0]]),
                     'token_gap': tokdist(s, rel[s]['parents'][0])}
                    for s in seeds if rel[s]['status'] == 'unique_parent' and B.TABLE_MARK not in blocks[s]]
            pairs = [{'a': x + 1, 'b': y + 1, 'block_gap': abs(pos[x] - pos[y]), 'token_gap': tokdist(x, y)}
                     for k, x in enumerate(seeds) for y in seeds[k + 1:]]
            rec['arms'][arm] = {
                'canonical_sha256': digest(body), 'wire_sha256': sha(wire.decode()), 'wire_bytes': len(wire),
                'local_m1_tokenizer_message_tokens': est, 'max_output_tokens': 8192,
                'units_1based': rep['units'], 'promoted_occurrences_1based': rep.get('promoted', []),
                'seed_positions_1based': {s + 1: pos[s] + 1 for s in seeds},
                'parent_positions_1based': {rel[s]['parents'][0] + 1: pos[rel[s]['parents'][0]] + 1 for s in seeds if rel[s]['status'] == 'unique_parent'},
                'seed_parent_proximity': prox, 'seed_seed_proximity': pairs,
                'Kendall_inversions': sum(order[i] > order[j] for i in range(n) for j in range(i + 1, n)),
                'D_token_proxy': sum(lens[i] * move[i] for i in range(n)) / den,
                'changed_occurrences': sum(pos[i] != i for i in range(n)),
                'checks': {k: True for k in ['strict_reparse', 'exact_multiset_and_multiplicity', 'source_tags', 'fixed_separator_slots',
                                             'instructions_and_supplemental_unchanged', 'non_promoted_relative_order', 'table_blocks_intact',
                                             'wire_ceiling_256000', 'context_budget_local_tokenizer', 'default_off_identity', 'request_config_unchanged']}}
            key = digest(body)
            if key not in seen:
                seen[key] = (q, name, arm)
                out.append({'question_id': q, 'seed_set': name, 'arm': arm, 'canonical_sha256': key,
                            'duplicate_of': None, 'request': body})
            else:
                rec['arms'][arm]['duplicate_of'] = '%s/%s/%s' % seen[key]
        lineage.append(rec)

with gzip.open(O / 'ABC_REQUESTS.jsonl.gz', 'wt', encoding='utf8') as f:
    for x in out:
        f.write(json.dumps(x, ensure_ascii=False) + '\n')
(O / 'LINEAGE_AND_INTEGRITY.json').write_text(json.dumps(lineage, indent=2, ensure_ascii=False) + '\n')

# ---------- WP2: fine-grained score coverage / missing inputs ----------
def readj(f): return [json.loads(l) for l in open(P / 'cp_transfer_audit_20261129' / f)]
whole = collections.defaultdict(set)
for f in ('WP2_FULL_CONTEXT_SCORES.jsonl', 'VAL6_SCORES_p1.jsonl', 'VAL6_SCORES_p2.jsonl', 'VAL6_SCORES_REUSED.jsonl'):
    for r in readj(f):
        if r.get('status') == 'ok' and 'ordinal' in r: whole[r['qid']].add(r['ordinal'])
span_scores = {r['id']: r for r in readj('WP2_SPAN_SCORES.jsonl')}
span_pairs = {p['pair_id']: p for p in json.load(open(P / 'cp_transfer_audit_20261129/WP2_SPAN_COHORT.json'))['pairs']}
lat = statistics.median(r['latency_seconds'] / r['input_tokens'] for f in ('WP2_FULL_CONTEXT_SCORES.jsonl', 'VAL6_SCORES_p1.jsonl')
                        for r in readj(f) if r.get('input_tokens') and r['status'] == 'ok')
span_report = []
for pid, r in span_scores.items():
    p = span_pairs[pid]
    qid = pid.split('_')[0]
    inwire = None
    if qid in frozen:
        _, _, _, _, bl, _ = _parse_main(frozen[qid]['request']['messages'][1]['content'])
        hits = [i + 1 for i, x in enumerate(bl) if p['evidence_text'].replace('\n', ' ') in x.replace('\n', ' ') or p['evidence_text'] in x]
        inwire = hits
    span_report.append({'id': pid, 'score': r['score'], 'evidence_sha_matches_cohort_text': r['evidence_sha256'] == sha(p['evidence_text']),
                        'question_sha_matches_cohort_text': r['question_sha256'] == sha(p['question']),
                        'verbatim_in_wire_blocks_1based': inwire,
                        'provenance': 'row text reconstructed from wire; NOT producer-authenticated'})
cov = []
for q in SEEDS:
    _, _, _, _, bl, _ = _parse_main(frozen[q]['request']['messages'][1]['content'])
    rel = B.wire_literal_relations(bl)
    children = [i for i in rel if rel[i]['status'] == 'unique_parent']
    longs = [i for i in range(len(bl)) if i not in children]
    # sub-block units without any cached score: sentences of long blocks lacking an emitted short twin
    nosub = [i for i in longs if not any(rel[j]['status'] == 'unique_parent' and rel[j]['parents'][0] == i for j in children)]
    toks = lambda ix: sum(len(TOK.encode(bl[i], add_special_tokens=False).ids) for i in ix)
    sent_units = sum(len(re.split(r'(?<=[.!?])\s+', _x)) for _x in (B._norm_body(bl[i])[1] for i in nosub))
    cov.append({'question_id': q, 'n_blocks': len(bl), 'whole_block_scores_cached': len(whole[q] & set(range(len(bl)))),
                'short_blocks_with_unique_wire_parent': len(children),
                'note_short_child_scores': 'a short emitted block IS an independently scored fine-grained unit (its own whole-block score); no derivation from parent scores',
                'sentence_level_scores_for_sub_block_units_cached': 0,
                'row_cell_scores_cached': [s['id'] for s in span_report if s['id'].startswith(q)],
                'long_blocks_without_emitted_short_twin': len(nosub), 'approx_sentence_units_in_them': sent_units,
                'estimated_new_local_inference_all_sentence_units': {
                    'units': sent_units, 'input_tokens_upper_bound_whole_blocks': toks(nosub),
                    'cpu_seconds_at_measured_%.4fs_per_token' % lat: round(toks(nosub) * lat * 1.0, 1),
                    'caveat': 'upper bound = tokens of the parent blocks; sentence-sized pairs are shorter; GPU154 CUDA driver down, CPU only'}})
(O / 'FINE_GRAINED_SCORE_COVERAGE.json').write_text(json.dumps({'cached_row_scores': span_report, 'per_question': cov,
    'seed_selection_whole_vs_fine_paired': [
        {'unit': 'q029 Li table U.S. Average row vs whole block 99', 'whole': next(x['score'] for x in sig['q029']['full_ranking'] if x['original_position']==99), 'fine': span_scores['q029_table_row0']['score']},
        {'unit': 'q004 Strubell NAS row vs whole block 39', 'whole': next(x['score'] for x in sig['q004']['full_ranking'] if x['original_position']==39), 'fine': span_scores['q004_table_row_NAS']['score']}],
    'missing': ['authenticated sentence boundaries (no producer node ids on wire)', 'sentence scores for sub-block units',
                'row/cell scores beyond 3 q029 rows + 1 q004 row + 1 q171 row', 'any score of a contextualized group (parent+child) as a unit']},
    indent=2, ensure_ascii=False) + '\n')

# ---------- exact cache search (effective request digests) ----------
want = {}
for rec in lineage:
    for arm, v in rec.get('arms', {}).items():
        if 'canonical_sha256' in v: want.setdefault(v['canonical_sha256'], []).append((rec['question_id'], rec['seed_set'], arm))
hits = collections.defaultdict(list)
for root, _, files in os.walk(P):
    for fn in files:
        if not fn.endswith(('.json', '.jsonl', '.gz', '.md')) or root.startswith(str(O)): continue
        fp = os.path.join(root, fn)
        try:
            data = (gzip.open(fp, 'rb') if fn.endswith('.gz') else open(fp, 'rb')).read()
        except Exception:
            continue
        for h in want:
            if h.encode() in data: hits[h].append(os.path.relpath(fp, P))
cache = {}
for h, who in want.items():
    names = ['/'.join(w) for w in who]
    cache[h[:16]] = {'arms': names, 'files_mentioning_hash': sorted(set(hits.get(h, [])))}
(O / 'EXACT_CACHE_SEARCH.json').write_text(json.dumps({'method': 'byte search of every research json/jsonl/gz/md for each canonical request sha256; a hit is only reusable if the same file also holds a saved response with identical wire hash and generation config',
    'results': cache}, indent=2) + '\n')

for rec in lineage:
    if not rec.get('eligible', True): print(rec['question_id'], 'INELIGIBLE'); continue
    print(rec['question_id'], rec['seed_set'], 'B==C', rec['B_equals_C_byte_identical'], 'B==A', rec['B_equals_A'], 'C==A', rec['C_equals_A'],
          {k: (v.get('Kendall_inversions'), v.get('units_1based'), v.get('duplicate_of')) for k, v in rec['arms'].items()})
print('unique requests written', len(out)); print('cache hits', {k: v['files_mentioning_hash'] for k, v in cache.items() if v['files_mentioning_hash']})
