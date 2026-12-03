"""Native SuRe (Kim et al., ICLR 2024; github bbuing9/ICLR24_SuRe @6320590) on saved WattBot contexts.

The official `functions` package (candidate generation, conditional summarization, verification, pairwise ranking, final selection)
is imported UNCHANGED from references/upstream/sure_iclr24. Only the transport is replaced: a module named `openai` exposing
ChatCompletion.create (the openai==0.28 interface the code calls) that sends the exact same single system message to the
production M1 backend (deepseek/deepseek-v4.1-flash-1017, wafer/us, reasoning effort medium) through CPProfileRun with a per-call
reservation on a dedicated hard-cap file. A failed or cap-refused call returns content 'N/A' (SuRe's own failure value), so
SuRe's internal retry loop never issues a paid retry.

ROLE note: SuRe sends its prompt as a single 'system' message (fine for gpt-3.5 in 2023). On this backend a system-only
message puts the model's reasoning into `content` (probe: smoke_v0_system_role/), which breaks SuRe's parsers; the identical
prompt text is therefore sent as the single 'user' message.

Input adaptation (documented): dataset item = {question, contexts=[{title: ref_id, text: passage}]} from the saved production
context (all passages, n_articles = number of passages); when answer_unit is a measurement unit, " (answer unit: U)" is appended
to the question, because WattBot values are scored in that unit.

  run.py --ids q1,q2,... --worker I --cap-usd 0.15
"""
import argparse, json, os, re, sys, types, threading
from decimal import Decimal
from pathlib import Path

M = Path('/mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026'); W = Path('/mmlab_students/storageStudents/nguyenvd/utrg-tribc/wt_sprint')
HERE = M / 'outputs/research/sure_native_20261204'; SURE = M / 'references/upstream/sure_iclr24'
CAP_FILE = HERE / 'SHARED_CAP.json'; RES = Decimal('0.008')
os.chdir(M); sys.path.insert(0, str(M))


def _load(name, path):
    import importlib.util
    s = importlib.util.spec_from_file_location(name, path); m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m


def passages(user):
    ctx = user.split('\nContext:\n', 1)[1].rsplit('\n\nReturn STRICT JSON', 1)[0]
    out = []
    for blk in ctx.split('\n---\n'):
        m = re.match(r'\s*\[ref_id=([A-Za-z0-9_.-]+)\]\s*(.*)', blk, re.S)
        if m:
            out.append({'title': m.group(1), 'text': m.group(2).strip()})
    return out


def stage_of(q):
    if 'provide two correct candidates' in q: return 'candidate'
    if 'act as a professional writer' in q: return 'summary'
    if 'Does the passage correctly support the prediction' in q: return 'verify'
    if 'determine which one provides a more informative answer' in q: return 'rank'
    return 'other'


def main(argv):
    ap = argparse.ArgumentParser(); ap.add_argument('--ids', required=True); ap.add_argument('--worker', type=int, required=True)
    ap.add_argument('--cap-usd', required=True); a = ap.parse_args(argv)
    regen = _load('evirag_retrieval_regen', W / 'repro/cp_runtime/evirag_retrieval_regen.py')
    import repro.stage15.stage15_runner as s15
    from repro.cp_runtime.run_profile import http_transport
    from repro.cp_runtime.profiles import CPProfileRun
    ids = a.ids.split(',')
    rows = {json.loads(l)['qid']: json.loads(l) for l in open(M / 'outputs/research/answer_audit_20261204/EXPOSED_SET.jsonl')}
    wd = HERE / f'worker_{a.worker}'; wd.mkdir(parents=True, exist_ok=True)
    cap = regen.SharedCap(CAP_FILE, Decimal(a.cap_usd))
    runner = CPProfileRun(out_dir=wd / 'calls', cap=Decimal(a.cap_usd), transport=http_transport(s15._load_openrouter_key()), existing_reservation=Decimal(0))
    dataset, q2id = [], {}
    for q in ids:
        r = rows[q]; unit = r['unit']
        question = r['question'] + (f' (answer unit: {unit})' if unit and unit != 'is_blank' else '')
        dataset.append({'qid': q, 'question': question, 'contexts': passages(r['request']['messages'][1]['content'])}); q2id[question] = q
    base = {k: v for k, v in rows[ids[0]]['request'].items() if k in ('model', 'max_tokens', 'stream', 'usage', 'reasoning', 'provider')}
    log = open(wd / 'calls.jsonl', 'a'); lock = threading.Lock(); state = {'cap': False}

    def create(model=None, messages=None, temperature=0, n=1, **kw):
        text = messages[0]['content']; qid = next((v for k, v in q2id.items() if k in text), None)
        with lock:
            state['n'] = state.get('n', 0) + 1; st = f"{stage_of(text)}_{state['n']:03d}"   # unique runner cache key per call
        rec = {'qid': qid, 'stage': st, 'prompt_chars': len(text)}
        content = 'N/A'
        if state['cap']:
            rec['status'] = 'skipped_cap'
        else:
            body = dict(base, messages=[{'role': 'user', 'content': text}], temperature=temperature)   # see ROLE note
            before = Decimal(runner.ledger.summary()['total_committed_usd'])
            try:
                cap.reserve(RES)
            except regen.CapReached as ex:
                state['cap'] = True; rec.update(status='cap_reached', error=str(ex))
            else:
                try:
                    resp = runner._dispatch(body, qid=qid, stage=st)[0]
                    content = ((resp.get('choices') or [{}])[0].get('message') or {}).get('content') or 'N/A'
                    rec['status'] = 'ok'
                except Exception as ex:
                    rec.update(status='error', error=f'{type(ex).__name__}: {ex}'[:300])
                spent = Decimal(runner.ledger.summary()['total_committed_usd']) - before
                cap.settle(spent if rec['status'] == 'ok' else max(spent, RES), RES); rec['cost'] = str(spent)
        rec['content'] = content
        with lock:
            log.write(json.dumps(rec, ensure_ascii=False) + '\n'); log.flush()
        print(qid, st, rec['status'], rec.get('cost'), repr(content[:60]), flush=True)
        return {'choices': [{'message': {'content': content}}]}

    shim = types.ModuleType('openai'); shim.api_key = None; shim.ChatCompletion = types.SimpleNamespace(create=create)
    sys.modules['openai'] = shim
    sys.path.insert(0, str(SURE))
    from functions import sure_infer
    # n_articles: SuRe indexes contexts cyclically (i % len); use exactly the saved passage count per item.
    # sure_infer takes one n_articles for the batch, so run one item per call to keep it equal to len(contexts).
    out = []
    for item in dataset:
        od = wd / item['qid']; od.mkdir(exist_ok=True)
        p = sure_infer('m1-backend', [item], iters=1, n_articles=len(item['contexts']), output_path=str(od))
        out.append({'qid': item['qid'], 'final': p[0][0]})
        json.dump(out, open(wd / 'final.json', 'w'), indent=1)


if __name__ == '__main__':
    main(sys.argv[1:])
