import json
T='outputs/research/phase2_failure_analysis_20261202/trace/'
prod={json.loads(l)['question_id']:json.loads(l) for l in open('outputs/research/phase2_live_eval_20261201/run/mock_predictions.jsonl')}
TG={'q281':['dodge2022:sec10:p12:s210','dodge2022:sec10:p12'],
    'q011':['luccioni2024:sec10:p14:s194','luccioni2024:sec10:p14:s191','luccioni2024:sec10:p14'],
    'q083':['patterson2021:sec7:p13:s169','patterson2021:sec7:p13']}
r=lambda l,n:(l.index(n)+1) if n in l else None
res={}
for q,nodes in TG.items():
    O=json.load(open(T+f'obs_{q}/OBSERVATION.json'))
    ident=O['final_request_sha256']==prod[q]['receipt']['final_request_sha256']
    print('='*70,q,'observer final request identical to production:',ident)
    for n in nodes:
        lex=[{'q':i,'bm25':r(x['bm25'],n),'bm25l':r(x['bm25l_full_top'],n),'fused':r(x['fused_full'],n),'returned':r(x['returned'],n),'limit':x['limit']} for i,x in enumerate(O['lexical'])]
        den=[{'k':x['k'],'returned':r(x['returned'],n),'deep_rank':r([a for a,_ in x['deep']],n),'deep_score':next((s for a,s in x['deep'] if a==n),None),'top1':x['deep'][0][1] if x['deep'] else None,'kth':x['deep'][x['k']-1][1] if len(x['deep'])>=x['k'] else None} for x in O['dense']]
        pk=[]
        for p in O['packer']:
            au=[a for a in p['receipt']['audit'] if a['node_id']==n]
            pk.append({'cand_rank':r(p['candidate_ids'],n),'n_cand':len(p['candidate_ids']),'in_dense':n in p['dense_ids'],'selected':n in p['selected_ids'],'audit':au})
        print(' ',n); print('    lexical',lex); print('    dense',den); print('    packer',json.dumps(pk)[:1500])
        res.setdefault(q,{})[n]={'lexical':lex,'dense':den,'packer':pk}
    res.setdefault(q,{})['identity']=ident
json.dump(res,open(T+'TRACE_RESULTS.json','w'),indent=1,default=str)
