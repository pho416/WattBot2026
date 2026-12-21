"""Independent answer derivation + blind evidence adjudication (gold-free; never shows the historical prediction to the derivation).

  derive     --set EXPOSED_SET.jsonl|TEST_SET.jsonl --out DIR --worker I --workers K --cap-usd C
  adjudicate --set ... --out DIR --worker I --workers K --cap-usd C     (only where derived != historical)

Derivation: the logged production M1 body (same context, same JSON contract) + an explicit derivation procedure in the system message,
reasoning effort high. Adjudication: the same M1 user message (question + full context) + both candidates with their derivations in a
hash-determined order (the adjudicator is not told which is historical); verdict 1 / 2 / neither.
Budget: ONE hard-cap file for all remaining work (answer_audit_20261204/SHARED_CAP.json), per-call reservation, no retries.
"""
import argparse, copy, hashlib, json, os, re, sys
from decimal import Decimal
from pathlib import Path

M = Path('/mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026'); W = Path('/mmlab_students/storageStudents/nguyenvd/utrg-tribc/wt_sprint')
os.chdir(M); sys.path.insert(0, str(M))
HERE = M / 'outputs/research/answer_audit_20261204'
CAP_FILE = HERE / 'SHARED_CAP.json'
RES = Decimal('0.012')

DERIVE = """Independent derivation procedure (write it inside "explanation" before answering, in this order):
REQUIREMENTS: the entity, the attribute or measurement asked, its scope/population, time and conditions, the answer_unit, and the answer form (single value, range [lower,upper], list (a,b), term, or True/False).
EVIDENCE: the decisive passage(s) as [ref_id] "verbatim quote" (copy exactly, at most two sentences each).
COMPETITORS: other values or terms in the context for a similar attribute and why each does not match the requirements (entity, scope, time, condition or statistical role), or "none".
OPERANDS (only if the answer must be derived): each operand as name = value unit [ref_id] "verbatim quote".
OPERATION: the single operation applied to the operands and its result, or "direct".
FORM: how the result is written in answer_value (no unit name; for a term, the source's own wording of exactly what is asked).
CITATIONS: the minimal set of ref_ids that supply the evidence or operands.
Then give answer, answer_value and ref_id consistent with this derivation. Keep the existing JSON keys."""

ADJ_SYSTEM = """You are an evidence adjudicator. Two candidate answers were derived from the same context for the same question. Decide which one the context supports better.
For each candidate check, against the context: (1) entity, attribute, scope, time, conditions and statistical role match the question; (2) its quoted evidence and operands actually appear in the context and say what the candidate claims; (3) any operation is the one the question requires and is computed correctly; (4) answer_value is in the requested unit and answer form; (5) cited ref_ids supply the used evidence.
Do not prefer a candidate because it is longer, more confident, or listed first. Return ONLY a JSON object:
{"requirements": "...", "candidate_1": "pass/fail per check with reasons", "candidate_2": "pass/fail per check with reasons", "verdict": "1" | "2" | "neither"}"""


def _load(name, path):
    import importlib.util
    s = importlib.util.spec_from_file_location(name, path); m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m


def expl_of(raw):
    m = re.search(r'"explanation"\s*:\s*"(.*?)",\s*"answer"', raw or '', re.S)
    return (m.group(1) if m else (raw or ''))[:6000]


def same_answer(a, b, unit):
    import Score as sc
    a, b = str(a), str(b)
    if a == b:
        return True
    try:                                   # symmetric: a range must not 'agree' with a single value inside it
        m = lambda x, y: bool(sc.row_bits({'answer_value': x, 'answer_unit': unit, 'ref_id': 'x'}, {'answer_value': y, 'answer_unit': unit, 'ref_id': 'x'})['val'])
        return m(a, b) and m(b, a)
    except Exception:
        return False


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument('cmd', choices=['derive', 'adjudicate']); ap.add_argument('--set', required=True); ap.add_argument('--out', required=True)
    ap.add_argument('--worker', type=int, default=0); ap.add_argument('--workers', type=int, default=1); ap.add_argument('--cap-usd', required=True)
    ap.add_argument('--effort', default='high')
    a = ap.parse_args(argv)
    regen = _load('evirag_retrieval_regen', W / 'repro/cp_runtime/evirag_retrieval_regen.py')
    import repro.stage15.stage15_runner as s15
    from repro.stage15.stage15_runner import parse_native_answer
    from repro.cp_runtime.run_profile import http_transport
    from repro.cp_runtime.profiles import CPProfileRun
    from repro.stage17.submit_pipeline import validate_and_ground_citations, load_metadata_index
    meta = load_metadata_index()
    rows = [json.loads(l) for l in open(a.set)]
    rows = [r for k, r in enumerate(rows) if k % a.workers == a.worker]
    out = Path(a.out); wd = out / f'worker_{a.worker}'; wd.mkdir(parents=True, exist_ok=True)
    cap = regen.SharedCap(CAP_FILE, Decimal(a.cap_usd))
    runner = CPProfileRun(out_dir=wd / a.cmd, cap=Decimal(a.cap_usd), transport=http_transport(s15._load_openrouter_key()), existing_reservation=Decimal(0))
    ck = wd / f'{a.cmd}.jsonl'
    done = {json.loads(l)['qid'] for l in ck.read_text().splitlines() if l.strip()} if ck.exists() else set()
    derived = {}
    if a.cmd == 'adjudicate':
        for f in out.glob('worker_*/derive.jsonl'):
            for l in open(f):
                d = json.loads(l); derived[d['qid']] = d

    def dispatch(body, q, stage):
        before = Decimal(runner.ledger.summary()['total_committed_usd'])
        cap.reserve(RES)
        try:
            resp = runner._dispatch(body, qid=q, stage=stage)[0]
        except BaseException:
            cap.settle(RES, RES); raise
        spent = Decimal(runner.ledger.summary()['total_committed_usd']) - before
        cap.settle(spent, RES)
        return resp, spent

    for r in rows:
        q = r['qid']
        if q in done:
            continue
        visible = set(re.findall(r'\[ref_id=([A-Za-z0-9_.-]+)', r['request']['messages'][1]['content']))
        rec = {'qid': q, 'historical': {'answer_value': r['prediction'].get('answer_value'), 'ref_id': r['prediction'].get('ref_id')}}
        try:
            if a.cmd == 'derive':
                body = copy.deepcopy(r['request']); body['messages'][0]['content'] += '\n\n' + DERIVE
                body['reasoning'] = {'effort': a.effort}
                resp, spent = dispatch(body, q, 'derive')
                raw = ((resp.get('choices') or [{}])[0].get('message') or {}).get('content') or ''
                parsed = parse_native_answer(raw, r['question'], r['unit'], deterministic_v2=True)
                grounded, _ = validate_and_ground_citations(parsed, visible_refs=visible, metadata_index=meta)
                rec.update(raw=raw, derived={'answer_value': grounded.get('answer_value'), 'ref_id': grounded.get('ref_id')}, cost=str(spent),
                           agree=same_answer(r['prediction'].get('answer_value'), grounded.get('answer_value'), r['unit']))
            else:
                d = derived.get(q)
                if not d or d.get('agree') or 'derived' not in d:
                    continue
                cands = [('historical', r['prediction'], expl_of(r.get('raw_content'))), ('derived', d['derived'], expl_of(d['raw']))]
                if int(hashlib.sha256(q.encode()).hexdigest(), 16) % 2:
                    cands = cands[::-1]
                user = r['request']['messages'][1]['content'] + '\n\n' + '\n\n'.join(
                    f"Candidate {i}: answer_value={c[1].get('answer_value')!r}; ref_id={c[1].get('ref_id')!r}\nDerivation: {c[2]}" for i, c in enumerate(cands, 1)) + '\n\nJSON:'
                body = copy.deepcopy(r['request']); body['messages'] = [{'role': 'system', 'content': ADJ_SYSTEM}, {'role': 'user', 'content': user}]
                body['reasoning'] = {'effort': a.effort}
                resp, spent = dispatch(body, q, 'adjudicate')
                raw = ((resp.get('choices') or [{}])[0].get('message') or {}).get('content') or ''
                m = re.search(r'"verdict"\s*:\s*"?(1|2|neither)', raw)
                v = m.group(1) if m else None
                rec.update(order=[c[0] for c in cands], raw=raw, verdict=v, chosen=(cands[int(v) - 1][0] if v in ('1', '2') else 'neither'), cost=str(spent))
            rec['status'] = 'completed'
        except regen.CapReached as ex:
            rec.update(status='cap_reached', error=str(ex))
        except Exception as ex:
            rec.update(status='error', error=f'{type(ex).__name__}: {ex}'[:300])
        with open(ck, 'a') as f:
            f.write(json.dumps(rec, ensure_ascii=False, default=str) + '\n')
        print(q, rec['status'], rec.get('agree', rec.get('chosen')), rec.get('cost'), flush=True)
        if rec['status'] == 'cap_reached':
            break


if __name__ == '__main__':
    main(sys.argv[1:])
