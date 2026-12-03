import sys,json,csv,collections,statistics
sys.path.insert(0,'.')
from ctxlib import *
import base59
S2=json.load(open(P/'qwen_original_c_s2_20261130/S2_RESULTS.json'));S1q=S2['S1_completed']['per_question_S1']
valid=sorted(q for q,r in INV.items() if r['status'] in('valid_changed','valid_unchanged') and q in S1q)
assert len(valid)==25,len(valid)
def feats(q):
    ba,order=c_order(q);n=len(ba);lens=[tok(b) for b in ba];posC={a:j for j,a in enumerate(order)}
    offA=[];t=0
    for L in lens:offA.append(t);t+=L
    offC={};t=0
    for a in order:offC[a]=t;t+=lens[a]
    prom=[a for a in order[:INV[q]['actual_promoted']]];srcs=[tag(b) for b in ba]
    jumps=sorted([a-posC[a] for a in prom if a>posC[a]],reverse=True)
    sc=sorted(SC[q].values(),reverse=True)
    def sw(seq):return sum(srcs[seq[i]]!=srcs[seq[i+1]] for i in range(min(len(seq),10)-1))
    topA=list(range(n))
    f={'question_id':q,'n_blocks':n,'status':INV[q]['status'],'promoted_n':len(prom),'promoted_frac':round(len(prom)/n,3),
       'max_upward_jump':jumps[0] if jumps else 0,'top3_mean_upward_jump':round(sum(jumps[:3])/3,1) if jumps else 0,
       'buried_table_or_visual_into_top10':sum(kind(ba[a]) in('table','visual') and a>=10 and posC[a]<10 for a in range(n)),
       'tables_visual_in_ctx':sum(kind(b)!='prose' for b in ba)}
    for k in (1,3,5):
        f[f'A_top{k}_mean_C_position']=round(sum(posC[a]+1 for a in range(k))/k,1);f[f'A_top{k}_max_C_position']=max(posC[a]+1 for a in range(k));f[f'A_top{k}_mean_token_push']=round(sum(offC[a]-offA[a] for a in range(k))/k)
    f['A_top1_in_C_top5']=posC[0]<5;f['A_top3_in_C_top10']=sum(posC[a]<10 for a in range(3))
    f['qwen_top1']=round(sc[0],3);f['qwen_top1_minus_top5']=round(sc[0]-sc[4],3);f['qwen_top1_minus_top2']=round(sc[0]-sc[1],3);f['n_positive']=sum(v>0 for v in SC[q].values())
    f['distinct_sources_among_positive']=len({srcs[a] for a,v in SC[q].items() if v>0})
    for nm,k in(('5',5),('10',10)):
        a_=len({srcs[a] for a in range(k)});c_=len({srcs[a] for a in order[:k]});f[f'distinct_src_top{nm}_A']=a_;f[f'distinct_src_top{nm}_C']=c_;f[f'distinct_src_top{nm}_delta']=c_-a_
    f['top10_source_switches_A']=sw(list(range(n)));f['top10_source_switches_C']=sw(order);f['top10_switch_delta']=f['top10_source_switches_C']-f['top10_source_switches_A']
    # Baseline A consensus (5-sample frozen pool, exact adaptive E5)
    b=base59.rows.get(q)
    if b:
        cnt=collections.Counter(c['answer'] for c in b['candidates']);top,cn=cnt.most_common(1)[0];corr=[c['answer'] for c in b['candidates'] if c['answer_bit']==1]
        f.update({'A5_vote_counts':dict(cnt),'A5_top_vote':f'{cn}/5','A5_e5_consumed':b['consumed'],'A5_e5_selected_correct':b['candidates'][b['e5_selected_index']-1]['answer_bit']==1,'A5_confident_wrong_consensus':cn>=3 and top not in corr and not b['gold_is_NA'] and b['candidates'][b['e5_selected_index']-1]['answer_bit']==0,
                  'A5_blank_votes':sum(c['answer']=='is_blank' for c in b['candidates']),'A5_e5_official':round(b['e5_score'],3)})
    s=S1q[q];f['S1_transition']=('I->C' if not s['A_correct'] and s['C_correct'] else 'C->I' if s['A_correct'] and not s['C_correct'] else 'C->C' if s['A_correct'] else 'I->I')
    if q in S2['questions']:
        v=S2['questions'][q];f['S1S2_A_correct_of3']=sum(r['correct'] for r in v['samples']['A']);f['S1S2_C_correct_of3']=sum(r['correct'] for r in v['samples']['C'])
    f['group']=('replicated_gain' if q in('q029','q009') else 'replicated_loss' if q in('q252','q025') else 'guard' if q in('q004','q061','q112') else 'other_screen')
    return f
rows=[feats(q) for q in valid]
json.dump(rows,open('WP2_GOLD_FREE_FEATURES_25Q.json','w'),indent=1,default=str)
keys=[k for k in rows[0] if k not in('A5_vote_counts',)]
with open('WP2_GOLD_FREE_FEATURES_25Q.csv','w',newline='') as fh:
    w=csv.DictWriter(fh,fieldnames=list(dict.fromkeys(k for r in rows for k in r if k!='A5_vote_counts')),extrasaction='ignore');w.writeheader();[w.writerow(r) for r in rows]
if __name__=='__main__':
    cols=['promoted_n','promoted_frac','max_upward_jump','top3_mean_upward_jump','buried_table_or_visual_into_top10','A_top1_max_C_position','A_top3_mean_C_position','A_top5_mean_token_push','qwen_top1_minus_top5','n_positive','distinct_source_among' if 0 else 'distinct_sources_among_positive','distinct_src_top5_delta','distinct_src_top10_delta','top10_switch_delta']
    print('%-6s %-16s %-5s '%('q','group','S1')+' '.join(c[:9].rjust(9) for c in cols)+'  A5top consensus')
    order={'replicated_gain':0,'replicated_loss':1,'guard':2,'other_screen':3}
    for r in sorted(rows,key=lambda r:(order[r['group']],r['question_id'])):
        print('%-6s %-16s %-5s '%(r['question_id'],r['group'],r['S1_transition'])+' '.join(str(r[c]).rjust(9) for c in cols),' ',r.get('A5_top_vote'),'CWC' if r.get('A5_confident_wrong_consensus') else '',r.get('A5_blank_votes'))
