"""Single frozen lexical quantity relationship diagnostic; no learned components."""
import collections,re
from repro.post_oracle.operand_organization import _VAL_UNIT_RE
from wattbot.figure_evidence import canonical_unit
STOP=set('what which when where how does from that this with into than have were been their they them more many much most about would could should between across reported using based after before average total number value percentage energy electricity water'.split())
REL=re.compile(r'(?i)\b(?:per|equivalent to|equivalent of|equals|equal to|compared to|versus|ratio)\b|=')
def dimension(unit):
 u=re.sub(r'\s+',' ',(canonical_unit(unit) or '').casefold()).strip()
 if u in {'wh','kwh','mwh','gwh','twh','megawatt-hour','megawatt-hours','megawatt hour','megawatt hours'}:return u,'energy'
 if u in {'year','years'}:return u,'time'
 if re.search(r'\bhouseholds?$',u):return u,'household_count'
 if u in {'l/kwh','liters/kwh','liter/kwh'} or ('water per' in u and 'kilowatt' in u):return u,'water_per_energy'
 if u in {'tco2','tco2e','kg co2','kg co2e'}:return u,'emissions'
 return u,'unknown'
def extract(question,block):
 tokens=set(re.findall(r'[A-Za-z0-9]{4,}',question.casefold()))-STOP
 block=re.sub(r'^\[ref_id=[^\]]+\]\s*','',block);block=re.sub(r'\s*---\s*$','',block)
 found={}
 for line in block.splitlines():
  s=' '.join(line.split()).casefold(); qhits=sorted(tokens & set(re.findall(r'[A-Za-z0-9]{4,}',s))); vals=[]
  for m in _VAL_UNIT_RE.finditer(s):
   unit,dim=dimension(m.group(2));vals.append({'value':m.group(1),'raw_unit':m.group(2),'normalized_unit':unit,'dimension':dim})
  dims=sorted({v['dimension'] for v in vals if v['dimension']!='unknown'})
  if len(vals)>=2 and len(dims)>=2 and REL.search(s) and qhits:found[s]={'statement':s,'quantities':vals,'dimensions':dims,'question_terms':qhits}
 return list(found.values())
def ordering(question,blocks,c_order):
 assert sorted(c_order)==list(range(len(blocks))); e=[extract(question,b) for b in blocks]; inverse=collections.defaultdict(list)
 for i,items in enumerate(e):
  if len(items)==1:inverse[items[0]['statement']].append(i)
 pairs={};group_info=[]
 for statement,ids in inverse.items():
  if len(ids)!=2:continue
  a,b=sorted(ids,key=c_order.index);pairs[a]=b;pairs[b]=a;group_info.append({'anchor_occurrence':a+1,'member_occurrence':b+1,**e[a][0]})
 anchors={v['anchor_occurrence']-1 for v in group_info};order=[];seen=set()
 for i in c_order:
  if i in seen:continue
  order.append(i);seen.add(i)
  if i in anchors:
   member=pairs[i];order.append(member);seen.add(member)
 assert sorted(order)==list(range(len(blocks)))
 return order,group_info,{'blocks_with_multiple_eligible_statements':sum(len(z)>1 for z in e),'statements_with_more_than_two_eligible_occurrences':sum(len(v)>2 for v in inverse.values()),'blocks_with_eligible_statements':sum(bool(z) for z in e)}
