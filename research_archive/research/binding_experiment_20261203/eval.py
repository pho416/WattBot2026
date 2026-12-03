"""Evaluation (eval-side; allowlisted gold only). Every arm's raw M1 output goes through the SAME production parse + grounding
(parse_native_answer deterministic_v2, validate_and_ground_citations against the request's visible refs); no E5, verifier or Layer 2.

Metrics per arm: official row score (0.75 value + 0.20 citation F1 + 0.05 NA), value accuracy, citation F1, and
binding = the chosen measurement/concept is the gold one, ignoring answer form and span length:
  numeric gold  -> some number in the answer equals some gold number within the official 0.1% tolerance;
  text gold     -> canonical gold and answer texts contain one another (non-empty).
"""
import collections, csv, glob, json, os, re, sys
M = '/mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026'; os.chdir(M); sys.path.insert(0, M)
sys.path.insert(1, M + '/outputs/research/phase2_failure_analysis_20261202')
import allowlist as al, Score as sc
from repro.stage15.stage15_runner import parse_native_answer
from repro.stage17.submit_pipeline import validate_and_ground_citations, load_metadata_index, parse_ref_id_list

E = M + '/outputs/research/binding_experiment_20261203'
G = al.gold(); META = load_metadata_index()
DIAG = open(E + '/DIAG_IDS.txt').read().split(); CTRL = open(E + '/CONTROL_IDS.txt').read().split()
ARMS = ['Bfinal', 'P', 'N', 'G0', 'G1', 'T1', 'G2']
NUM = re.compile(r'-?\d[\d,]*\.?\d*(?:[eE][-+]?\d+)?')


def nums(s):
    out = []
    for t in NUM.findall(str(s)):
        try:
            out.append(float(t.replace(',', '')))
        except ValueError:
            pass
    return out


def final_predictions():
    """Existing final predictions after E5 (+verifier/Layer 2): B for B contexts; production finals for production contexts."""
    out = {}
    for f in ['outputs/research/phase2_live_eval_20261201/run/mock_predictions.jsonl', 'outputs/research/canonical_candidate_v2_59q_dev_20261201/mock_predictions.jsonl']:
        for l in open(f):
            r = json.loads(l); out.setdefault(r['question_id'], r['prediction'])
    for f in glob.glob('outputs/research/abc_matched_20261202/B/worker_*/predictions.jsonl'):
        for l in open(f):
            r = json.loads(l); out[r['question_id']] = r['prediction']
    return out


def grade(q, raw, visible, pred=None):
    g = G[q]; unit = (g['answer_unit'] or 'is_blank').strip() or 'is_blank'
    try:
        if pred is not None:
            p = pred
        else:
            parsed = parse_native_answer(raw or '', g['question'], unit, deterministic_v2=True)
            p, _ = validate_and_ground_citations(parsed, visible_refs=visible, metadata_index=META)
    except Exception as ex:
        p = {'answer_value': 'is_blank', 'ref_id': 'is_blank', 'error': str(ex)[:80]}
    rl = parse_ref_id_list(p.get('ref_id')); r = 'is_blank' if not rl else json.dumps(rl)
    bits = sc.row_bits(g, {'answer_value': str(p.get('answer_value')), 'answer_unit': g.get('answer_unit') or '', 'ref_id': r})
    f1 = float(sc.ref_prf(g['ref_id'], r)[2])
    gv, av = g['answer_value'], str(p.get('answer_value'))
    gn = nums(gv)
    if gn and all(re.fullmatch(r'[\s\[\]\(\),.\d-]*', x) for x in [gv]):
        bind = any(abs(a - b) <= 1e-3 * max(abs(b), 1e-9) for a in nums(av) for b in gn)
    else:
        cg, ca = sc.canon_text(gv), sc.canon_text(av)
        bind = bool(cg and ca and ca != 'is_blank' and (cg in ca or ca in cg))
    return {'value': av, 'refs': rl, 'score': 0.75 * float(bits['val']) + 0.2 * f1 + 0.05 * float(bits.get('na', 0)),
            'val': bool(bits['val']), 'f1': f1, 'bind': bind}


def main():
    recs = {}
    for f in sorted(glob.glob(E + '/worker_*/records.jsonl')):
        for l in open(f):
            r = json.loads(l)
            if r.get('status') == 'completed':
                recs[r['question_id']] = r
    ctx = __import__('importlib').util
    spec = ctx.spec_from_file_location('r', E + '/run.py'); run = ctx.module_from_spec(spec); spec.loader.exec_module(run)
    C = run.contexts(set(recs))
    table = {}; FINAL = final_predictions()
    for q, r in sorted(recs.items()):
        visible = set(re.findall(r'\[ref_id=([A-Za-z0-9_.-]+)', C[q]['effective']['messages'][1]['content']))
        row = {'Bfinal': grade(q, None, visible, FINAL[q]), 'P': grade(q, r['P_raw'], visible)}
        row['_gated'] = r.get('gated'); row['_src'] = r['context_source']
        for a in ARMS[1:]:
            if a in r['arms']:
                row[a] = grade(q, r['arms'][a]['raw'], visible)
        table[q] = row
    out = {'per_question': table, 'summary': {}}
    gated = [q for q in table if table[q]['_gated']]; ungated = [q for q in table if not table[q]['_gated']]
    for name, ids in (('diagnosis', DIAG), ('controls', CTRL), ('controls_gated', [q for q in CTRL if q in gated]),
                      ('controls_ungated', [q for q in CTRL if q in ungated]), ('all', DIAG + CTRL), ('all_ungated', [q for q in DIAG + CTRL if q in ungated])):
        ids = [q for q in ids if q in table]
        s = {}
        for a in ARMS:
            xs = [table[q][a] for q in ids if a in table[q]]
            if xs:
                s[a] = {'n': len(xs), 'score': round(sum(x['score'] for x in xs) / len(xs), 4), 'val': sum(x['val'] for x in xs),
                        'bind': sum(x['bind'] for x in xs), 'f1': round(sum(x['f1'] for x in xs) / len(xs), 3)}
        out['summary'][name] = {'n': len(ids), **s}
        print(f'== {name} (n={len(ids)})')
        for a, v in s.items():
            print(f"  {a:3} n={v['n']:2} score {v['score']:.4f}  value {v['val']:2}/{v['n']}  binding {v['bind']:2}/{v['n']}  citeF1 {v['f1']:.3f}")
    print('\nper question (value | binding):')
    for q in [x for x in DIAG + CTRL if x in table]:
        cells = ' '.join(f"{a}:{'V' if table[q][a]['val'] else ('b' if table[q][a]['bind'] else '-')}" for a in ARMS if a in table[q])
        vals = ' | '.join(f"{a}={table[q][a]['value'][:14]}" for a in ARMS if a in table[q])
        print(f"{q} {'D' if q in DIAG else 'C'}{'g' if table[q]['_gated'] else 'u'} gold={G[q]['answer_value'][:18]:18} {cells}   {vals}")
    json.dump(out, open(E + '/RESULTS.json', 'w'), indent=1)


if __name__ == '__main__':
    main()
