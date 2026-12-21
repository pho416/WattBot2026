"""Render self-contained local comparison Canvas from recorded evidence."""
import json
from pathlib import Path
import re

OUT=Path('E:/WattBot2026/outputs/research/backbone_duel_20261114')
analysis=json.loads((OUT/'step6_mechanism_analysis.json').read_text())
old=json.loads((OUT/'paired_evaluation.json').read_text())
names={'repaired_wattbot':'Repaired WattBot','paperqa_source_native':'PaperQA2','kohaku_source_native':'KohakuRAG'}
data={'recommendation':analysis['recommendation'],
    'historical_metrics':[{'name':names[c],**{k:m[k] for k in ['official_score','answer_correctness','citation_f1']}} for c,m in old['candidates'].items()],
    'cases':[],'budget':old['budget']['charged_dollars'],
    'confirmation_protocol':json.loads((OUT/'confirmation/protocol.json').read_text())}
patterns={'q562':r'up to 53|53%', 'q516':r'31%', 'q470':r'19,000|19K',
    'q514':r'precision requires|80 GB', 'q338':r'We present|ML.ENERGY',
    'q301':r'embodied|manufactur', 'q085':r'1,287|1287|24 MWh|55X', 'q215':r'1\.65'}
for item in analysis['questions']:
    case={'id':item['question']['id'],'question':item['question']['question'],'systems':[]}
    for candidate,e in item['candidates'].items():
        passages=[]
        for p in e['used_evidence']:
            text=p.get('original_text',p.get('text',''))
            match=re.search(patterns[case['id']],text,re.I)
            if not match:
                continue
            excerpt=text[max(0,match.start()-120):match.end()+420]
            if any(x['quote']==excerpt for x in passages):
                continue
            passages.append({'source':p['doc_id'],'page':p.get('page'),
                'source_id':p.get('source_id',p.get('node_id',p.get('id'))),'quote':excerpt})
            if len(passages)>=2:
                break
        case['systems'].append({'name':names[candidate],'answer':e['submission']['answer_value'],
            'correct':e['official']['value_correct'],'score':e['official']['official_row_score'],
            'f1':e['official']['citation_f1'],'retrieved':e['retrieved_documents'],
            'citations':e['exported_citation_documents'],'diagnosis':e['mechanism_explanation'],
            'categories':e['mechanism_categories'],'passages':passages})
    data['cases'].append(case)
result=OUT/'confirmation/paired_evaluation.json'
if result.exists():
    confirmation=json.loads(result.read_text())
    data['confirmation_metrics']=[{'name':names[c],**{k:m[k] for k in ['official_score','answer_correctness','citation_f1']}} for c,m in confirmation['candidates'].items()]
    data['paired']=confirmation['paired_paperqa_differences']
    data['budget']=confirmation['global_budget']['charged_dollars']
    review=json.loads((OUT/'confirmation/mechanism_evidence.json').read_text())
    for item in review['questions']:
        case={'id':item['question']['id'],'question':item['question']['question'],'systems':[]}
        for candidate,e in item['candidates'].items():
            citations=[] if e['submission']['ref_id']=='is_blank' else json.loads(e['submission']['ref_id'])
            passages=[]
            for p in e['evidence']:
                if p['doc_id'] not in citations:continue
                if candidate=='paperqa_source_native' and not p['used']:continue
                excerpt=p['text'][:600]
                if any(x['quote']==excerpt for x in passages):continue
                passages.append({'source':p['doc_id'],'page':p.get('page'),
                    'source_id':p.get('source_id',p.get('node_id',p.get('id'))),'quote':excerpt})
                if len(passages)==2:break
            case['systems'].append({'name':names[candidate],'answer':e['submission']['answer_value'],
                'correct':e['official']['value_correct'],'score':e['official']['official_row_score'],
                'f1':e['official']['citation_f1'],'retrieved':e['supplied_documents'],
                'citations':citations,'diagnosis':e['mechanism_explanation'],
                'categories':e['mechanism_categories'],'passages':passages})
        data['cases'].append(case)
    data['operations']=[{'name':names[c],'median_seconds':m['elapsed_seconds_median'],
        'cost':confirmation['costs'][c]['actual_dollars'],'timeouts':sum(m['truncation_reasons'].values())}
        for c,m in review['operational_summary'].items()]
recommendation=OUT/'step6_recommendation.json'
if recommendation.exists():
    data['recommendation']=json.loads(recommendation.read_text())['recommendation']
script='''import { Stack, Grid, H1, H2, H3, Text, Table, Select, useState, useHostTheme } from "cursor/canvas";
const data = __DATA__;
export default function BackboneEvidence() {
 const theme=useHostTheme();
 const [selected,setSelected]=useState("q301");
 const item=data.cases.find(x=>x.id===selected)!;
 const metrics=(rows: {name:string;official_score:number;answer_correctness:number;citation_f1:number}[])=>rows.map(x=>[x.name,x.official_score.toFixed(4),(100*x.answer_correctness).toFixed(1)+"%",x.citation_f1.toFixed(4)]);
 return <Stack gap={18} style={{padding:24,color:theme.text.primary,background:theme.bg.editor,maxWidth:1400}}>
  <H1>WattBot 2026: backbone evidence</H1>
  <Text weight="semibold" style={{color:theme.accent.primary}}>{data.recommendation}</Text>
  <H2>Original eight exposed development cases</H2>
  <Table headers={["Candidate","Official score (0–1)","Answer correctness","Mean citation F1"]} rows={metrics(data.historical_metrics)} />
  <Text tone="secondary">Source: unchanged official scorer and all 24 frozen real predictions, 14 November 2026. A higher total score does not establish stronger retrieval.</Text>
  {"confirmation_metrics" in data && <><H2>Balanced 18-question confirmation</H2><Table headers={["Candidate","Official score (0–1)","Answer correctness","Mean citation F1"]} rows={metrics(data.confirmation_metrics as {name:string;official_score:number;answer_correctness:number;citation_f1:number}[])} /><Text tone="secondary">Three primary cases each: numeric/unit, quote, table, math, figure, cross-document. The 64 locked development and 49 frozen validation questions are preserved.</Text></>}
  {"paired" in data && <><Text weight="semibold">PaperQA2 and KohakuRAG tie: 10/18 correct each. The predeclared confirmation gate fails.</Text><Text>PaperQA minus Kohaku paired score difference: 0.0000; 95% bootstrap interval −0.1306 to 0.1491. This balanced development sample does not establish a strongest backbone.</Text></>}
  {"operations" in data && <><H2>Measured operation on 18 confirmation cases</H2><Table headers={["Candidate","Median question latency (seconds)","Provider cost (USD)","Wall-clock timeouts"]} rows={data.operations.map(x=>[x.name,x.median_seconds.toFixed(2),x.cost,String(x.timeouts)])}/><Text tone="secondary">Completed-prediction latency excludes initialization and failed attempts. Provider charges include preserved incomplete attempts; global liability also includes conservative legacy carry.</Text></>}
  <H2>Inspect all 26 development mechanisms</H2>
  <Select value={selected} onChange={setSelected} options={data.cases.map(x=>({value:x.id,label:x.id+" · "+x.question}))} />
  <Text weight="semibold">{item.question}</Text>
  <Grid columns={3} gap={24} align="start">
   {item.systems.map(s=><Stack key={s.name} gap={10}>
    <H3>{s.name}</H3>
    <Text weight="semibold">Answer: {s.answer}</Text>
    <Text>Official row {s.score.toFixed(4)} · citation F1 {s.f1.toFixed(4)} · {s.correct?"value correct":"value incorrect"}</Text>
    <Text>{s.diagnosis}</Text>
    <Text tone="secondary">Cited documents: {s.citations.join(", ")||"none"}</Text>
    <details><summary>Supplied / gathered document IDs ({s.retrieved.length})</summary><Text>{s.retrieved.join(", ")}</Text></details>
    {s.passages.map((p,i)=><div key={i} style={{borderLeft:"2px solid "+theme.stroke.primary,paddingLeft:12}}><Text tone="secondary">{p.source} · page {p.page} · {p.source_id}</Text><Text style={{whiteSpace:"pre-wrap"}}>{p.quote}</Text></div>)}
   </Stack>)}
  </Grid>
  <H2>What distinguishes the native mechanisms</H2>
  <Table headers={["Mechanism","PaperQA2","KohakuRAG"]} rows={[
   ["Retrieval","Tantivy document search, then BGE chunk vectors/MMR; iterative tool decisions","Global Jina node vectors, query expansion/frequency reranking"],
   ["Context","Scored model summaries, followed by synthesis","Original sentence/paragraph text with explicit parent expansion"],
   ["Evidence risks","Can omit operands or prefer an approximate quote; complete search-hit IDs were not retained historically","Larger/repeated contexts; document IDs do not identify exact attended snippets"],
   ["Stopping","Native Complete; historical q516 hit the 12-step cap, confirmation q083/q482 hit 500-second wall-clock limits","Bounded planner/retrieve/generate path"],
   ["Observed counterexamples","q514 correct number without the direct requirement passage; q085 picks authentic ~55×","q085 calculates 1287/24 correctly; q301 prose is correct but value misreads the unit sentinel"]
  ]} />
  <Text tone="secondary">These are configured native candidates with different parsers, embeddings and prompts. They do not isolate architecture alone. Historical PaperQA document IDs shown above are gathered-context IDs; full search-hit membership was not saved.</Text>
  <H2>Budget and preservation</H2>
  <Text>Global accounted API liability: ${data.budget} / $2.00. The working ceiling is $1.80, leaving a $0.20 safety reserve. All physical calls and retries use the shared pre-dispatch reservation guard. Historical predictions, official scoring rules and native source checkpoints are preserved.</Text>
 </Stack>;
}
'''.replace('__DATA__',json.dumps(data,ensure_ascii=False))
target=Path('C:/Users/tribu/.cursor/projects/e/canvases/wattbot-backbone-evidence.canvas.tsx')
target.write_text(script,encoding='utf-8')
print(target)
