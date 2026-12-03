"""Read-only historical prediction and transport inspection; no paid calls."""
from collections import Counter, defaultdict
from datetime import datetime, timezone
import csv
import json
from pathlib import Path
import re
import sys

ROOT = Path('E:/WattBot2026')
sys.path.insert(0, str(ROOT))
from wattbot.common import file_hash
from wattbot.storage import save
OUT = ROOT / 'outputs/research/backbone_duel_20261114'
CANDIDATES = ['repaired_wattbot', 'paperqa_source_native', 'kohaku_source_native']


def build():
    protocol = json.loads((OUT / 'protocol.json').read_text())
    questions = {q['id']: q for q in json.loads((OUT / 'inputs.json').read_text())}
    evaluation = json.loads((OUT / 'paired_evaluation.json').read_text())
    frozen = json.loads((OUT / 'prediction_freeze.json').read_text())
    for hashes in frozen['predictions'].values():
        assert all(file_hash(OUT / p) == h for p, h in hashes.items())
    directory = ROOT / 'outputs/research/backbone_api_budget'
    ledger = json.loads((directory / 'global_budget.json').read_text())
    transport = defaultdict(list)
    all_tools = defaultdict(dict)
    for entry in ledger['entries']:
        key = (entry['candidate'], entry['question_id'])
        request = json.loads((directory / f'request-{entry["number"]:04d}.json').read_text())
        response = json.loads((directory / f'response-{entry["number"]:04d}.json').read_text())
        message = response['choices'][0]['message']
        tools = message.get('tool_calls') or []
        for tool in tools:
            all_tools[key][tool['id']] = tool
        for msg in request['messages']:
            for tool in msg.get('tool_calls') or []:
                all_tools[key][tool['id']] = tool
        transport[key].append({'number':entry['number'], 'request_hash':entry['request_hash'],
            'request_path':str((directory / f'request-{entry["number"]:04d}.json').relative_to(ROOT)),
            'response_path':str((directory / f'response-{entry["number"]:04d}.json').relative_to(ROOT)),
            'seconds':entry['seconds'], 'cost':entry['actual_cost'],
            'kind':'agent_tool_selection' if request.get('tools') else 'model_generation',
            'native_tool_calls':tools, 'response_content':message.get('content'),
            'request_message_characters':sum(len(str(m.get('content') or '')) for m in request['messages'])})
    result = []
    for qid in protocol['question_ids']:
        item = {'question':questions[qid], 'candidates':{}}
        for candidate in CANDIDATES:
            path = OUT / 'live' / candidate / 'questions' / (qid + '.json')
            record = json.loads(path.read_text())
            entry = {'prediction_path':str(path.relative_to(ROOT)), 'prediction_sha256':file_hash(path),
                'submission':record['submission'], 'status':record['status'],
                'official':next(r for r in evaluation['candidates'][candidate]['per_question'] if r['id']==qid),
                'transport':transport[candidate,qid], 'native_tool_calls':list(all_tools[candidate,qid].values()),
                'native_trace':record['upstream_trace'], 'retrieved_documents':[], 'used_evidence':[]}
            if candidate == 'repaired_wattbot':
                entry['retrieved_documents'] = sorted({r['doc_id'] for ranks in record['candidates']['rankings'].values() for r in ranks})
                entry['used_evidence'] = record['evidence']
                entry['proof'] = record['proof']
                entry['rounds'] = record.get('rounds')
                entry['assembly'] = record.get('assembly')
            elif candidate == 'paperqa_source_native':
                session = record['native_session']
                entry['native_session'] = session
                entry['tool_actions'] = record['tool_actions']
                entry['timeout_or_truncated'] = record.get('native_timeout_fallback',False)
                contexts = []
                for context in session['contexts']:
                    source = json.loads(context['text']['wattbot_provenance'])
                    contexts.append({'id':context['id'], 'doc_id':source['doc_id'], 'page':source['page'],
                        'source_id':source['id'], 'original_text':source['text'],
                        'summary':context['context'], 'score':context.get('score'),
                        'used_in_answer':context['id'] in session['used_contexts']})
                entry['retrieved_documents'] = sorted({c['doc_id'] for c in contexts})
                entry['used_evidence'] = contexts
                # The saved session's contexts are gathered evidence, not the
                # complete corpus-search hit list. Original tool responses in
                # paid request histories preserve search-only hits separately.
                entry['retrieval_scope_note'] = 'Gathered-context documents; complete search-hit provenance is in original tool-response histories.'
            else:
                entry['retrieved_documents'] = sorted({e['doc_id'] for e in record['evidence']})
                entry['used_evidence'] = record['evidence']
                entry['native_answer'] = record['native_answer']
                entry['retrieval_queries_saved_field'] = record['retrieval_queries']
                entry['raw_response'] = record['raw_response']
            item['candidates'][candidate] = entry
        result.append(item)
    save(OUT / 'step6_evidence_inventory.json', {'created_at':datetime.now(timezone.utc).isoformat(),
        'historical_predictions_unchanged':True, 'questions':result, 'paid_calls':0})
    for item in result:
        print('\nQUESTION',item['question'])
        for candidate, entry in item['candidates'].items():
            print(candidate, entry['submission'], '\nRETRIEVED',entry['retrieved_documents'])
            if candidate == 'paperqa_source_native':
                print('TOOLS', [t['function'] for t in entry['native_tool_calls']])
                print('HISTORY',entry['native_session']['tool_history'])
                print('NATIVE_ANSWER',entry['native_session']['answer'])
            elif candidate == 'repaired_wattbot':
                print('PROOF',json.dumps(entry['proof'],ensure_ascii=False)[:7000])
            else:
                print('NATIVE',entry['native_answer'])


if __name__ == '__main__':
    build()
