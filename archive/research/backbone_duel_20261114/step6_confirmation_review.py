"""Post-freeze evidence inventory and operational accounting; no model calls."""
from collections import Counter
import csv
from decimal import Decimal
import json
from pathlib import Path
import sys

ROOT=Path('E:/WattBot2026');sys.path.insert(0,str(ROOT))
from wattbot.common import file_hash,reference_ids
from wattbot.storage import save
OUT=ROOT/'outputs/research/backbone_duel_20261114';RUN=OUT/'confirmation'

def build():
    assert json.loads((RUN/'completion.json').read_text())['three_way_complete']
    assert json.loads((RUN/'source_fidelity.json').read_text())['passed']
    protocol=json.loads((RUN/'protocol.json').read_text())
    freeze=json.loads((RUN/'prediction_freeze.json').read_text())
    evaluation=json.loads((RUN/'paired_evaluation.json').read_text())
    questions={q['id']:q for q in json.loads((RUN/'inputs.json').read_text())}
    ids=set(protocol['question_ids']);gold={}
    for row in csv.DictReader((ROOT/'data/raw/train_QA.csv').open(encoding='utf-8-sig',newline='')):
        if row['id'] in ids:gold[row['id']]={k:row[k] for k in ('answer_value','answer_unit','ref_id')}
    entries=json.loads((ROOT/'outputs/research/backbone_api_budget/global_budget.json').read_text())['entries']
    result=[]
    for qid in protocol['question_ids']:
        item={'question':questions[qid],'primary_stratum':protocol['primary_stratum'][qid],
              'gold':gold[qid],'candidates':{}}
        refs=set(reference_ids(gold[qid]['ref_id']))
        for candidate in protocol['candidates']:
            path=RUN/'live'/candidate/'questions'/(qid+'.json')
            assert file_hash(path)==freeze['predictions'][candidate][path.relative_to(RUN).as_posix()]
            record=json.loads(path.read_text());evidence=[];actions=[]
            if candidate=='paperqa_source_native':
                session=record['native_session'];used=set(session['used_contexts'])
                for context in session['contexts']:
                    source=json.loads(context['text']['wattbot_provenance'])
                    evidence.append({'source_id':source['id'],'context_id':context['id'],
                        'doc_id':source['doc_id'],'page':source['page'],'text':source['text'],
                        'summary':context['context'],'score':context['score'],'used':context['id'] in used})
                history=record['native_state_history']
                retrieved=sorted({d for state in history for d in state['documents']})
                final_search=history[-1]['documents']
                for message in record['tool_actions']:
                    actions.extend(t['function'] for t in message.get('tool_calls',[]))
                native={'answer':session['answer'],'raw_answer':session['raw_answer'],
                    'actions':actions,'truncation':record['native_truncation_reason'],
                    'status':record.get('native_status'),'final_search_documents':final_search}
            else:
                evidence=record['evidence']
                retrieved=sorted({r['doc_id'] for ranks in record['candidates']['rankings'].values() for r in ranks}) if candidate=='repaired_wattbot' else sorted({e['doc_id'] for e in evidence})
                native=({k:record.get(k) for k in ('proof','rounds','assembly')} if candidate=='repaired_wattbot' else {k:record[k] for k in ('native_answer','raw_response','retrieval_queries')})
            supplied=sorted({e['doc_id'] for e in evidence})
            charges=[e for e in entries if e['candidate']==candidate and e['question_id']==qid]
            assert all(e['status']=='completed' for e in charges)
            official=next(r for r in evaluation['candidates'][candidate]['per_question'] if r['id']==qid)
            entry={'prediction':path.relative_to(OUT).as_posix(),'sha256':file_hash(path),
                'submission':record['submission'],'status':record['status'],'official':official,
                'retrieved_documents':retrieved,'supplied_documents':supplied,
                'gold_documents_retrieved':sorted(refs&set(retrieved)),
                'gold_documents_supplied':sorted(refs&set(supplied)),
                'all_gold_documents_retrieved':bool(refs) and refs<=set(retrieved),
                'all_gold_documents_supplied':bool(refs) and refs<=set(supplied),
                'coverage_limitation':'Document overlap only. Source membership does not prove complete fact/operand support. PaperQA retrieved set is the union across recorded states; Kohaku set is native supplied snippets, not all vector hits.',
                'evidence':evidence,'native':native,'elapsed_seconds':record['elapsed_seconds'],
                'api_calls_including_failed_attempts':len(charges),
                'actual_dollars':str(sum((Decimal(e['actual_cost']) for e in charges),Decimal(0)))}
            item['candidates'][candidate]=entry
        result.append(item)
    summary={}
    import numpy as np
    for candidate in protocol['candidates']:
        rows=[q['candidates'][candidate] for q in result];times=[r['elapsed_seconds'] for r in rows]
        summary[candidate]={'all_gold_documents_retrieved':sum(r['all_gold_documents_retrieved'] for r in rows),
            'all_gold_documents_supplied':sum(r['all_gold_documents_supplied'] for r in rows),
            'elapsed_seconds_sum':sum(times),'elapsed_seconds_median':float(np.median(times)),
            'elapsed_seconds_p95':float(np.quantile(times,.95)),
            'truncation_reasons':dict(Counter(reason for r in rows for reason in r['native'].get('truncation',[]))),
            'latency_note':'Completed prediction durations; administrative failed attempts and worker initialization/interruptions are separate.'}
    save(RUN/'mechanism_evidence.json',{'questions':result,'operational_summary':summary,'paid_calls':0,
        'preserved_failures':['q342_paperqa_request_bound_execution_error.json','q342_paperqa_socket_denial_execution_error.json']})
    for q in result:
        print('\nQUESTION',q['question'],'GOLD',q['gold'])
        for candidate,e in q['candidates'].items():
            print(candidate,'VALUE',e['submission']['answer_value'],'CORRECT',e['official']['value_correct'],
                'F1',e['official']['citation_f1'],'GOLD_DOCS_SUPPLIED',e['gold_documents_supplied'])
            print('EXPLANATION',e['submission']['explanation'])
            if candidate=='paperqa_source_native':print('NATIVE',e['native']['answer'],'TOOLS',e['native']['actions'])
            elif candidate=='repaired_wattbot':print('PROOF',e['native']['proof'])
    print('OPERATIONAL',json.dumps(summary))

if __name__=='__main__':build()
