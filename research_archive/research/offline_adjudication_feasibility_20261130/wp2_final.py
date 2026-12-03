import sys,json
sys.path.insert(0,'.')
from lib import *
auto=json.load(open('_wp2_auto.json'))
def snip(q,doc,rx,w=170):
    for i,b in enumerate(blocks(A[q])):
        t=norm(b)
        if tag(b)==doc:
            m=re.search(rx,t)
            if m:return {'A_ordinal':i+1,'source':doc,'verbatim':t[max(0,m.start()-w):m.end()+w]}
    return None
EV={'q029':[snip('q029','talukder2026',r'Excluding hydroelectricity'),snip('q029','li2025b',r'3\.1 L/kWh \[8\]'),snip('q029','amazon2023',r'0\.18 liters')],
 'q009':[snip('q009','jegham2025',r'35,000'),snip('q009','wpf2026',r'(?i)single-family'),snip('q009','shehabi2024',r'6\.7 million')],
 'q052':[snip('q052','luccioni2024',r'0\.06-2\.9 kWh'),snip('q052','luccioni2024',r'image generation 2\.907'),snip('q052','luccioni2024',r'mean consumption is 2\.9kWh')],
 'q252':[snip('q252','gao2025',r'lifetime\s+of a graphics'),snip('q252','shehabi2024',r'average lifetime for servers'),snip('q252','luccioni2025a',r'theoretically last about five years')],
 'q025':[snip('q025','luccioni2025a',r'30% of all PPAs'),snip('q025','wu2021b',r'30% of the cumulative total')]}
V={ # verdicts: category, rationale (observed vs interpretation), flip risk for negative controls
 'q029':('SUFFICIENT_FROM_CITED_BLOCKS','Qualifier is verbatim in the same sentence as the number: Talukder "Excluding hydroelectricity ... as high as 1.8 L/kWh"; Li states national average "consumption ... 3.1 L/kWh" with no exclusion. Whether "excluding hydro" is the wrong scope for "water consumed generating U.S. electricity" is an interpretation, but the distinguishing text is present. Within-A pool is unanimous (5/5 wrong), so only an A-vs-C trigger can reach it.','n/a (A wrong)'),
 'q009':('AMBIGUOUS_IN_SOURCE_TEXT','Source-grounded household denominators coexist (Jegham 35,000 residential households / 377,685 MWh; WPF single-family 10,000-11,000 kWh; Shehabi 6.7M households). The question ("U.S. household-years") fixes none; gold ref patterson2021 is absent from CP. Wording does not decide which benchmark is right.','n/a (A wrong)'),
 'q052':('AMBIGUOUS_IN_SOURCE_TEXT','Same block holds the prose range end "0.06-2.9 kWh" and the Table 2 mean "image generation 2.907 3.31". Same entity, metric and timeframe; the two values differ only in precision. Question says "average ... at the very top of the range reported", which can be read either way. Not a scope disagreement.','mirrors q183 (identical pool 2.907x3 / 2.9x2, same paper, opposite gold)'),
 'q252':('SUFFICIENT_WITH_TOP_K_SUPPLEMENT','Direct block states GPU and 4 years verbatim, undated ("one industry expert"). Shehabi blocks state "servers" and 2000-2023 assumptions (the hardware noun sits in the neighbouring block 6; block 9 alone lacks it). Luccioni says GPUs "theoretically" last ~five years: same hardware, different qualifier. Abstaining candidates emit empty citations, so the packet needs the number-claim rule (retrieved Shehabi 9/6/3) plus the non-abstaining cluster citations (Gao 14/23/15). The question asks for "2024", which the direct block lacks, so a valid abstention cannot be excluded.','abstaining A samples 2/5 (negative control for any rule that favours answering)'),
 'q025':('SUFFICIENT_FROM_CITED_BLOCKS','Luccioni states "30% of all PPAs purchased by corporations worldwide", matching the question verbatim; Wu states 30% of the cumulative renewable-energy capacities purchased. Different measures, both visible in the citation set. Both candidates agree on 30, so the effect is on citation precision only.','E5 already .933; citation-only'),
 'q137':('AMBIGUOUS_IN_SOURCE_TEXT','Derived values 14.1 / 14 / 14.0 / 13.96 vary only by rounding; all inside the gold range, so every variant scores 1.0. Adjudication cannot add value and could only introduce a format change.','low harm (all variants scorer-correct)'),
 'q138':('SUFFICIENT_FROM_CITED_BLOCKS','"electricity" is a truncated form of "electricity generation"; the longer phrase is the complete claim and is what 6 of 7 candidates give.','low'),
 'q156':('AMBIGUOUS_IN_SOURCE_TEXT','1.45 vs 1.44 are both derived roundings inside the gold range; they differ in citations (dodge2022+patterson2021 vs patterson2021). Source text does not prefer either.','low harm on answer, citation-only'),
 'q176':('AMBIGUOUS_IN_SOURCE_TEXT','Candidates give "transparency and accountability", "public oversight and market responses" and a combined phrase for a causal chain; earlier audits found the source supports a chain containing both. S1 showed A and C both answering the second phrase, so the baseline majority is fragile.','HIGH: E5 currently 1.0 on 3/5 votes'),
 'q183':('AMBIGUOUS_IN_SOURCE_TEXT','Same evidence and pool as q052 (2.907x3, 2.9x2) but gold is 2.907 ("average ... for 1,000 image generation inferences"). A rule that fixes q052 by preferring 2.9 breaks q183, and vice versa.','HIGH: mirrors q052, E5 1.0'),
 'q293':('SUFFICIENT_FROM_CITED_BLOCKS','The cited text states "real income effect" verbatim; "income effect" is a substring. The fuller phrase is directly grounded.','low'),
 'q515':('SUFFICIENT_FROM_CITED_BLOCKS','"(15,14.6)" and "[15,14.6]" are the same content with different brackets: a serialization difference, not a source disagreement.','none (format only)')}
for q,r in auto.items():
    r['verbatim_evidence']=[x for x in EV.get(q,[]) if x];v=V[q];r['sufficiency_verdict']=v[0];r['verdict_rationale']=v[1];r['flip_risk']=v[2]
    r['abstention_empty_citation_handling']=('all abstaining candidates (A:2, C:3) emit empty formal citations; packet rule: number+unit-word claims from the abstaining explanation matched against the WHOLE context, unioned with the cited blocks of non-abstaining candidates' if q=='q252' else 'n/a (no abstaining cluster)')
    r.pop('negative_control',None);r['negative_control']=q in ('q137','q176','q183','q293','q515')
json.dump(auto,open('WP2_EVIDENCE_SUFFICIENCY_PACKETS.json','w'),indent=1,ensure_ascii=False)
import collections;print(collections.Counter(r['sufficiency_verdict'] for r in auto.values()))
for q in ('q029','q009','q052','q252','q025'):print(q,[ (e['source'],e['A_ordinal']) for e in auto[q]['verbatim_evidence']],auto[q]['packet_union_proxy_tokens'],auto[q]['full_cp_proxy_tokens'])
print(auto['q009']['verbatim_evidence'][0]['verbatim'][:300])
