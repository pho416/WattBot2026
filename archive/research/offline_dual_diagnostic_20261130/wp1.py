import sys,json,re,collections
sys.path.insert(0,'.')
from ctxlib import *
PATS={
 'q029':[('GOLD_operand Li table (EWIF 3.142)','li2025b',r'Pinned-PDF table grid li2025b'),('GOLD_operand Li prose 3.1 L/kWh sentence','li2025b',r'3\.1 L/kWh \[8\]'),('GOLD_qualifier Li scope-2 definition paragraph','li2025b',r'2\.2\.2 Scope-2 Water Usage'),
         ('GOLD_operand AWS WUE 0.18 sentence','amazon2023',r'0\.18 liters of water per kilowatt-hour'),('COMPETING Talukder 1.8 L/kWh (hydro-excluded)','talukder2026',r'1\.8'),('COMPETING Han U.S.-level WUE 0.14','han2026',r'0\.14 L/kWh')],
 'q009':[('GOLD/accepted Jegham GPT-3 1,287 MWh','jegham2025',r'1,287'),('GOLD/accepted Jegham residential households 377,685 MWh / 35,000','jegham2025',r'377,685'),('numerator Chen 1.29 GWh','chen2025grid',r'1\.29 GWh'),
         ('COMPETING WPF single-family 10,000-11,000 kWh','wpf2026',r'10,000.{0,5}11,000'),('COMPETING Shehabi 6.7 million households','shehabi2024',r'6\.7 million')],
 'q252':[('DIRECT gao expert sentence: GPU lifetime 4 years','gao2025',r'lifetime\s+of\s+a\s+graphics'),('DIRECT gao "after 4 years GPU performance no longer guaranteed"','gao2025',r'after 4 years'),('DIRECT gao parent page block (contains 4-year sentence context)','gao2025',r'GAO-25-107172 16'),
         ('COMPETING shehabi server lifetime assumption (4.4 / 5.7 years)','shehabi2024',r'5\.7|4\.4 years'),('COMPETING luccioni theoretical ~five-year hardware lifetime','luccioni2025a',r'(?i)five years|5 years'),('COMPETING morrison GPU lifetime/turnover text','morrison2025',r'(?i)lifetime|lifespan')],
 'q025':[('GOLD direct PPA short: ~30% of all PPAs','luccioni2025a',r'30% of all PPAs'),('GOLD parent paragraph of direct PPA sentence','luccioni2025a',r'FAccT ’25, June 23–26, 2025, Athens, Greece Luccioni et al\. Indirect'),
         ('COMPETING Wu short: 30% cumulative renewable capacity','wu2021b',r'30%'),('COMPETING Wu parent','wu2021b',r'Energy Information 5|wu2021b')]}
def tr(q):
    ba,order=c_order(q);posC={a:j for j,a in enumerate(order)};lens=[tok(b) for b in ba];offA=[];t=0
    for L in lens:offA.append(t);t+=L
    offC={};t=0
    for a in order:offC[a]=t;t+=lens[a]
    prom=set(order[:INV[q]['actual_promoted']]);out=[];used=set()
    for lab,src,rx in PATS[q]:
        for i,b in enumerate(ba):
            if tag(b)==src and re.search(rx,b) and (i,lab) not in used:
                if lab.startswith('COMPETING Wu parent') and 'Energy Information' not in b and len(b)<3000:continue
                out.append({'label':lab,'A_ordinal':i+1,'C_position':posC[i]+1,'source':src,'type':kind(b),'proxy_tokens':lens[i],'A_token_offset':offA[i],'C_token_offset':offC[i],'qwen_score':round(SC[q][i],3),'promoted':i in prom,'head':re.sub(r'\s+',' ',b)[:80]});used.add((i,lab))
    topk={}
    for name,seq in(('A',list(range(len(ba)))),('C',order)):
        topk[name]={'top5':[(tag(ba[i]),kind(ba[i])) for i in seq[:5]],'top10_sources':collections.Counter(tag(ba[i]) for i in seq[:10]),'top10_distinct':len({tag(ba[i]) for i in seq[:10]})}
    return {'n_blocks':len(ba),'promoted':INV[q]['actual_promoted'],'status':INV[q]['status'],'blocks':out,'top_k_composition':{k:{'top5':v['top5'],'top10_source_counts':dict(v['top10_sources']),'top10_distinct_sources':v['top10_distinct']} for k,v in topk.items()}}
if __name__=='__main__':
    res={q:tr(q) for q in PATS};json.dump(res,open('WP1_CONTRAST_FORENSICS.json','w'),indent=1,ensure_ascii=False)
    for q,r in res.items():
        print('##',q,'promoted',r['promoted'],'of',r['n_blocks'])
        for b in r['blocks']:print('  %-62s %-14s A#%-3d off%-6d -> C#%-3d off%-6d tok%-5d s=%6.2f %s'%(b['label'][:62],b['source'],b['A_ordinal'],b['A_token_offset'],b['C_position'],b['C_token_offset'],b['proxy_tokens'],b['qwen_score'],'PROM' if b['promoted'] else ''))
        for k in 'AC':print('  top5',k,r['top_k_composition'][k]['top5'],'distinct10',r['top_k_composition'][k]['top10_distinct_sources'])
