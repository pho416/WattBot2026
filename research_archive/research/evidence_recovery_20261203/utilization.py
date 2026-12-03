"""Zero-cost: what happened to B's role-admitted evidence (relevance, redundancy, placement, graph, samples, reasoning, citation)."""
import json, glob, re, sys, collections, csv, importlib.util
M = '/mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026'; W = '/mmlab_students/storageStudents/nguyenvd/utrg-tribc/wt_sprint'
sys.path.insert(0, M); import wattbot; wattbot.__path__.append(W + '/wattbot')
s = importlib.util.spec_from_file_location('ec', W + '/wattbot/cp_evidence_completion.py'); ec = importlib.util.module_from_spec(s); s.loader.exec_module(ec)
from wattbot import cp_evirag_retrieval as er
NUM = re.compile(r'(?<![\w.])\d[\d,]*(?:\.\d+)?')
def nums(t): return {x.replace(',', '') for x in NUM.findall(t)}
def refs(p):
    v = p.get('ref_id'); return set(re.findall(r'[A-Za-z0-9_.-]+', str(v or ''))) - {'is_blank'}
base = {json.loads(l)['question_id']: json.loads(l)['prediction'] for l in open(M + '/outputs/submission_20261202/MERGED_PREDICTIONS.jsonl')}
plan = {json.loads(l)['qid']: json.loads(l) for l in open(M + '/outputs/submission_evirag_retrieval_20261202/PLAN.jsonl')}
C = collections.Counter(); per = []
for f in glob.glob(M + '/outputs/submission_evirag_retrieval_20261202/worker_*/predictions.jsonl'):
    for l in open(f):
        r = json.loads(l)
        if r['status'] != 'completed': continue
        q = r['question_id']; it = plan[q]; prof = ec.profile(it['question'], it['answer_unit'])
        _, ob, _ = er.split_context(it['request']); _, eb, _ = er.split_context(r['enriched_request'])
        added = eb[len(ob):]
        otext = ' '.join(ob); onums = nums(otext); odocs = set(re.findall(r'\[ref_id=([A-Za-z0-9_.-]+)', otext))
        info = []
        for b in added:
            ref = er._HEAD.match(b).group(1); t = er._HEAD.sub('', b, count=1)
            sc = ec.block_score(t, prof)
            rel = ec.role_gate('precision', sc, prof) or (sc['entity'] and sc['cov'] >= 0.34)
            novel_nums = nums(t) - onums
            info.append({'ref': ref, 'new_doc': ref not in odocs, 'relevant': rel, 'novel_numbers': bool(novel_nums), 'nn': novel_nums, 'cov': sc['cov']})
        p = r['prediction']; cited = refs(p)
        expl = ' '.join(str((s_.get('parsed') or {}).get(k, '')) for s_ in r['samples'] for k in ('answer', 'explanation', 'answer_value'))
        graph_docs = {d for _, d in (r.get('graph') or {}).get('passages') or []}
        sample_cites = set().union(*[refs(s_.get('parsed') or {}) for s_ in r['samples']]) if r['samples'] else set()
        newd = {i['ref'] for i in info if i['new_doc']}
        useful = [i for i in info if i['relevant'] and i['novel_numbers']]
        used_in_reasoning = any(n in nums(expl) and len(n) > 1 for i in info for n in i['nn'])
        row = {'q': q, 'added': len(info), 'irrelevant': sum(not i['relevant'] for i in info), 'redundant_relevant': sum(i['relevant'] and not i['novel_numbers'] for i in info),
               'useful': len(useful), 'new_docs': len(newd), 'graph_used': bool((r.get('graph') or {}).get('used')), 'graph_has_new': bool(newd & graph_docs),
               'sample_cites_new': bool(newd & sample_cites), 'final_cites_new': bool(newd & cited), 'reasoning_uses_added': used_in_reasoning,
               'answer_changed_vs_A': str(p.get('answer_value')) != str(base[q].get('answer_value')), 'n_samples': len(r['samples'])}
        per.append(row)
        for k in ('added', 'irrelevant', 'redundant_relevant', 'useful'): C[k] += row[k]
        for k in ('graph_used', 'graph_has_new', 'sample_cites_new', 'final_cites_new', 'reasoning_uses_added', 'answer_changed_vs_A'): C[k] += row[k]
        C['q_with_useful'] += row['useful'] > 0; C['q_useful_and_used'] += row['useful'] > 0 and row['reasoning_uses_added']
        C['q_used_not_cited'] += row['reasoning_uses_added'] and not row['final_cites_new']
        C['changed_and_used'] += row['answer_changed_vs_A'] and row['reasoning_uses_added']; C['n'] += 1
        C['multi_sample'] += row['n_samples'] > 1; C['sample_cites_new_final_not'] += row['sample_cites_new'] and not row['final_cites_new']
print(dict(C))
json.dump(per, open(M + '/outputs/research/evidence_recovery_20261203/UTILIZATION.json', 'w'))
