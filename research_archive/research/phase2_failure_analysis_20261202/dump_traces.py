"""Offline trace dump for the 14 imperfect cohort questions (saved artifacts only)."""
import json, csv, re, sys
O = 'outputs/research/phase2_live_eval_20261201/'; A = 'outputs/research/phase2_failure_analysis_20261202/'
gold = {r['id']: r for r in csv.DictReader(open('data/raw/train_QA.csv', encoding='utf-8-sig'))}
recs = {json.loads(l)['question_id']: json.loads(l) for l in open(O + 'run/mock_predictions.jsonl')}
reqs = [json.loads(l) for l in open(O + 'run/requests.jsonl')]
Q = sys.argv[1:]
for q in Q:
    r = recs[q]; g = gold[q]
    print('=' * 100); print(q, '| Q:', g['question']); print('GOLD value:', g['answer_value'], '| unit:', g['answer_unit'], '| refs:', g['ref_id'])
    print('GOLD answer:', g['answer'][:300]); print('GOLD support:', g['supporting_materials'][:700]); print('GOLD expl:', g['explanation'][:400])
    pr = r.get('planner_repair') or {}
    print('PLANNER final_queries:', json.dumps(pr.get('final_queries'))[:600], '| p1:', pr.get('status') or pr.get('decision'))
    m1 = [x for x in reqs if x['question_id'] == q and x['stage'].startswith('m1')]
    if m1:
        body = m1[0]['request']; msgs = body['messages']; user = msgs[-1]['content'] if isinstance(msgs[-1]['content'], str) else json.dumps(msgs[-1]['content'])
        srcs = re.findall(r'\[([a-z]+\d{4}[a-z]*)\]|source[_ ]id["\s:=]+([a-z]+\d{4}[a-z]*)', user)
        S = sorted({a or b for a, b in srcs}); print('M1 calls:', len(m1), '| ctx chars:', len(user), '| sources in ctx:', S)
        gref = re.findall(r'[a-z]+\d{4}[a-z]*', g['ref_id']); print('gold refs present in ctx:', {x: (x in user) for x in gref})
        # gold support key phrase presence
        sup = g['supporting_materials']
        for frag in re.split(r'(?<=[.;])\s+', sup)[:4]:
            frag = frag.strip()[:80]
            if len(frag) > 25: print('  support frag in ctx?', frag in user, '|', frag)
        open(A + f'ctx_{q}.txt', 'w').write(user)
    for i, s in enumerate(r.get('samples') or []):
        p = s['parsed']; print(f'  S{i}: val={p.get("answer_value")!r} refs={s["grounding"].get("kept")} ans={str(p.get("answer"))[:140]!r}')
        print(f'       expl={str(p.get("explanation"))[:420]!r}')
    print('E5:', json.dumps(r['selection'])[:500])
    v = r.get('verifier') or {}; print('VERIFIER:', v.get('status'), v.get('decision'), str(v.get('reason'))[:200])
    print('LAYER2:', json.dumps(r.get('layer2'))[:900])
    p = r['prediction']; print('FINAL:', p['answer_value'], p['ref_id'], '| expl:', p['explanation'][:300])
