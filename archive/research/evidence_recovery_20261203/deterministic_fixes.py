"""Zero-cost evaluation of deterministic answer-format/citation interventions on exposed predictions (allowlist gold)."""
import json, glob, sys, re, collections
M = '/mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026'; sys.path.insert(0, M); sys.path.insert(1, M + '/outputs/research/phase2_failure_analysis_20261202')
import os; os.chdir(M)
import allowlist as al, Score as sc
from repro.stage17.submit_pipeline import parse_ref_id_list
G = al.gold()
NUM = re.compile(r'(?<![\w.])[-+]?\d[\d,]*(?:\.\d+)?')
HEAD = re.compile(r'\[ref_id=([A-Za-z0-9_.-]+)[^\]]*\]')
def official(q, val, refs):
    g = G[q]; r = 'is_blank' if not refs else json.dumps(refs)
    b = sc.row_bits(g, {'answer_value': str(val), 'answer_unit': g.get('answer_unit') or '', 'ref_id': r})
    return 0.75 * float(b['val']) + 0.20 * float(sc.ref_prf(g['ref_id'], r)[2]) + 0.05 * float(b.get('na', 0))
def blocks(req):
    body = req['messages'][1]['content']
    out = collections.defaultdict(str)
    for b in body.split('\n---\n'):
        m = HEAD.search(b)
        if m: out[m.group(1)] += ' ' + b
    return out
def contains(text, val):
    t = sc.canon_text(text)
    vs = [x.replace(',', '') for x in NUM.findall(str(val))]
    if vs and len(vs) == len(NUM.findall(str(val))) and re.fullmatch(r'[\d.,\-+\s%]+', str(val).strip()):
        tn = {x.replace(',', '') for x in NUM.findall(text)}
        def eq(a, b):
            try: return abs(float(a) - float(b)) <= 1e-9 * max(1, abs(float(b)))
            except ValueError: return False
        return all(any(eq(v, x) for x in tn) for v in vs)
    cv = sc.canon_text(val)
    return bool(cv) and cv in t
def prune(val, refs, req):
    if len(refs) <= 1 or str(val) == 'is_blank': return refs
    bl = blocks(req); keep = [r for r in refs if contains(bl.get(r, ''), val)]
    return keep if keep else refs
D = 'outputs/research/phase2_failure_analysis_20261202'; A, Actx = {}, {}
for run in ('sl_run', 'sl_run2'):
    for l in open(f'{D}/{run}/sl_predictions.jsonl'): r = json.loads(l); A[r['question_id']] = r['prediction']
    for l in open(f'{D}/{run}/requests.jsonl'):
        x = json.loads(l)
        if x['stage'] == 'm1:1': Actx[x['question_id']] = x['request']
B = {json.loads(l)['question_id']: json.loads(l) for f in glob.glob('outputs/research/abc_matched_20261202/B/worker_*/predictions.jsonl') for l in open(f)}
sets = {'A60': [(q, A[q], Actx[q]) for q in A if q in G], 'B20': [(q, B[q]['prediction'], B[q]['enriched_request']) for q in B if q in G]}
for name, items in sets.items():
    t = collections.Counter(); ch = []
    for q, p, req in items:
        refs = parse_ref_id_list(p.get('ref_id')); val = p.get('answer_value')
        s0 = official(q, val, refs); pr = prune(val, refs, req); s1 = official(q, val, pr)
        t['n'] += 1; t['s0'] += s0; t['s1'] += s1
        if pr != refs: ch.append((q, round(s1 - s0, 3)))
    print(f"{name}: citation pruning {t['s0']/t['n']:.4f} -> {t['s1']/t['n']:.4f} | changed {len(ch)}: {ch}")
# list-format gold questions on all exposed with predictions
dev = {r['qid']: r for r in json.load(open('outputs/research/canonical_candidate_v2_59q_dev_20261201/DEV_59Q_RESULTS.json')) if r['qid'] in G}
for q, g in sorted(G.items()):
    if sc.listish_kind(g['answer_value']) == 'list' or (sc.listish_kind(g['answer_value']) == 'range' and not sc.both_numeric('1', '1')):
        pv = A.get(q, {}).get('answer_value') if q in A else (dev[q]['answer_value'] if q in dev else None)
        print('LIST gold', q, repr(g['answer_value']), '| pred', repr(pv), '| Q:', g['question'][:110])
