"""Adapted SuRe as an answer selector over a common candidate pool (historical final + SuRe candidates).

Pool: historical final answer_value (first; SuRe's tie rule then keeps it) + SuRe's candidates, deduplicated by gold-free mutual
scorer-equivalence; an is_blank historical answer is not a selectable candidate. Validation questions get SuRe's native candidate
generation (official get_query_candidate + post_process_candidate, unchanged).

S1 native SuRe: official gen_summary_mcq (choices = pool) / verification / ranking_summary / postprocess_rank prompts unchanged.
   Existing native summaries of SuRe candidates are reused (their choices list was SuRe's pair); missing ones are generated.
S2 same native summaries; question-conditioned validity (VERIFY_QC) and order-swapped pairwise ranking (RANK_QC).
S3 provenance-preserving candidate-conditioned summaries (SUMMARY_PP) + VERIFY_QC + RANK_QC.
Selection (SuRe's get_final_pred_sure generalised to k candidates): every pair is ranked in both orders and combined with the
two validity verdicts exactly as SuRe does for its pair; candidate score = sum of its pair scores; ties -> earliest (historical).

  adapted.py --ids q1,q2 --worker I --cap-usd 0.15 [--generate]   (--generate: run native SuRe candidate generation)
"""
import argparse, hashlib, itertools, json, os, re, sys
from decimal import Decimal
from pathlib import Path
import numpy as np

M = Path('/mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026'); W = Path('/mmlab_students/storageStudents/nguyenvd/utrg-tribc/wt_sprint')
HERE = M / 'outputs/research/sure_native_20261204'; OUT = HERE / 'adapted'; SURE = M / 'references/upstream/sure_iclr24'
CAP_FILE = OUT / 'SHARED_CAP.json'; RES = Decimal('0.008')
os.chdir(M); sys.path.insert(0, str(M)); sys.path.insert(1, str(HERE)); sys.path.insert(2, str(SURE))
import types
sys.modules.setdefault('openai', types.ModuleType('openai'))
from functions.gen_candidates import get_query_candidate, post_process_candidate
from functions.gen_summary import gen_summary_mcq, convert_choices_to_texts
from functions.verification import verification, ranking_summary, postprocess_rank
from functions.get_preds import error_check_fin

SUMMARY_PP = """Your job is to write an evidence passage that supports the given prediction about the question, using only the supporting passages above.
Rules:
1. Quote each decisive piece of evidence verbatim in double quotes, followed by its source as [Title] (the passage Title is its source id).
2. Copy numbers, units and experimental conditions exactly as written. Never round, convert or paraphrase a decisive number.
3. State the entity, measured quantity, scope or population, conditions and time that the quoted evidence refers to.
4. If the prediction is computed from several values, list each operand as: name = value unit [Title] "quote", then the operation and its result.
5. If the passages only mention the predicted value in a different role, entity or scope, or do not support it, say exactly that instead of inventing support.
After you write, please write [DONE] to indicate you are done. Do not write a prefix (e.g., "Response:") while writing a passage."""

VERIFY_QC = """Question:
{q}
Answer unit: {unit}

Prediction:
{pred}

Passage:
{passage}

Does the passage show that the prediction is the exact answer to the question: the same entity, measured quantity, scope or population, conditions and time, statistical role, and the requested answer form (single value, range, list or term) in the requested unit? Evidence that merely mentions the value, or supports it for a different entity, scope, condition or role, does not count. Choices: [True, False]. Answer:"""

RANK_QC = """Question: Given the following passages, each written to support one candidate answer, determine which candidate answers the question exactly as asked.

Passage 1 (candidate: {c1}):
{p1}

Passage 2 (candidate: {c2}):
{p2}

Target Question:
{q}
Answer unit: {unit}

Your Task:
Check which candidate matches what the question requests: the entity, the measured quantity, its scope or population, conditions and time, its statistical role, and the answer form (single value vs range vs list; the specific term asked for). Do not prefer a candidate because it is longer, more detailed, more numerically precise or broader. Choices: [Passage 1, Passage 2].

Answer:"""


def _load(name, path):
    import importlib.util
    s = importlib.util.spec_from_file_location(name, path); m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m


def passages(user):
    ctx = user.split('\nContext:\n', 1)[1].rsplit('\n\nReturn STRICT JSON', 1)[0]
    out = []
    for blk in ctx.split('\n---\n'):
        m = re.match(r'\s*\[ref_id=([A-Za-z0-9_.-]+)\]\s*(.*)', blk, re.S)
        if m: out.append({'title': m.group(1), 'text': m.group(2).strip()})
    return out


def same(a, b, unit):
    import Score as sc
    if a.strip().lower() == b.strip().lower(): return True
    m = lambda x, y: bool(sc.row_bits({'answer_value': x, 'answer_unit': unit, 'ref_id': 'x'}, {'answer_value': y, 'answer_unit': unit, 'ref_id': 'x'})['val'])
    try: return m(a, b) and m(b, a)
    except Exception: return False


def to_value(text, unit):          # identical to eval.to_value (copied so the run never imports the gold-reading eval module)
    t = (text or '').strip(); NUM = r'(?<![\d.])-?\d+(?:\.\d+)?'
    if unit and unit != 'is_blank':
        s = re.sub(r'(?<=\d),(?=\d{3})', '', t); n = re.findall(NUM, s)
        if len(n) >= 2 and re.search(r'\d\s*(?:-|–|to)\s*-?\d', s): return f'[{n[0]},{n[1]}]'
        return n[0] if n else t
    return t.strip(' .,;:"\'')


def pair_score(r, v1, v2):
    """SuRe get_final_pred_sure for one pair: r = rank vector [p1, p2] from order-swapped ranking."""
    r = np.array(r, dtype=float)
    if ('True' in v1 and 'True' in v2) or ('False' in v1 and 'False' in v2): return r
    if 'True' in v1 and error_check_fin(v2): return 0.5 * r + 0.5 * np.array([1, 0])
    if error_check_fin(v1) and 'True' in v2: return 0.5 * r + 0.5 * np.array([0, 1])
    return r


def rank_vec(a1, a2):
    res = postprocess_rank(a1.strip(), a2.strip())
    return [1, 0] if res == 0 else [0, 1] if res == 1 else [0.5, 0.5]


def select(k, verdicts, ranks):
    score = np.zeros(k)
    for (i, j), rv in ranks.items():
        s = pair_score(rv, verdicts[i], verdicts[j]); score[i] += s[0]; score[j] += s[1]
    return int(np.argmax(score)), score.tolist()        # argmax returns the earliest index on ties (historical first)


def main(argv):
    ap = argparse.ArgumentParser(); ap.add_argument('--ids', required=True); ap.add_argument('--worker', type=int, required=True)
    ap.add_argument('--cap-usd', required=True); ap.add_argument('--runner-cap-usd', default=None); ap.add_argument('--generate', action='store_true')
    ap.add_argument('--s3-only', action='store_true', help='validation: frozen S3 only (no native summaries, no S1/S2)')
    ap.add_argument('--arms', default='S1,S2,S3'); ap.add_argument('--pool-file', default=None, help='frozen pools (VAL_COHORT/VAL_POOLS json)')
    ap.add_argument('--generate-only', action='store_true', help='native SuRe candidate generation only -> adapted/gen/<q>.json'); a = ap.parse_args(argv)
    ARMS = {'S3'} if a.s3_only else set(a.arms.split(','))
    frozen = json.load(open(a.pool_file))['pools'] if a.pool_file else {}
    regen = _load('evirag_retrieval_regen', W / 'repro/cp_runtime/evirag_retrieval_regen.py')
    import repro.stage15.stage15_runner as s15
    from repro.cp_runtime.run_profile import http_transport
    from repro.cp_runtime.profiles import CPProfileRun
    rows = {json.loads(l)['qid']: json.loads(l) for l in open(M / 'outputs/research/answer_audit_20261204/EXPOSED_SET.jsonl')}
    from repro.stage15.stage15_runner import parse_native_answer
    from repro.stage17.submit_pipeline import validate_and_ground_citations, load_metadata_index, parse_ref_id_list
    meta = load_metadata_index()

    def prod_norm(r, v):   # FIX (2026-12-04 audit): candidates get the production answer normaliser, as E5 samples do
        raw = json.dumps({'explanation': '', 'answer': str(v), 'answer_value': str(v), 'ref_id': ['x']})
        return str(parse_native_answer(raw, r['question'], r['unit'], deterministic_v2=True).get('answer_value'))
    wd = OUT / f'worker_{a.worker}'; wd.mkdir(parents=True, exist_ok=True)
    cap = regen.SharedCap(CAP_FILE, Decimal(a.cap_usd))
    runner = CPProfileRun(out_dir=wd / 'calls', cap=Decimal(a.runner_cap_usd or a.cap_usd), transport=http_transport(s15._load_openrouter_key()), existing_reservation=Decimal(0))
    log = open(wd / 'calls.jsonl', 'a'); state = {'cap': False}

    def call(qid, kind, text, base):
        st = f"{kind}:{hashlib.sha256(text.encode()).hexdigest()[:16]}"
        rec = {'qid': qid, 'stage': st, 'prompt_chars': len(text)}; content = 'N/A'
        if state['cap']: rec['status'] = 'skipped_cap'
        else:
            body = dict(base, messages=[{'role': 'user', 'content': text}], temperature=0)
            before = Decimal(runner.ledger.summary()['total_committed_usd'])
            try: cap.reserve(RES)
            except regen.CapReached as ex: state['cap'] = True; rec.update(status='cap_reached', error=str(ex))
            else:
                try:
                    resp = runner._dispatch(body, qid=qid, stage=st)[0]
                    content = ((resp.get('choices') or [{}])[0].get('message') or {}).get('content') or 'N/A'; rec['status'] = 'ok'
                except Exception as ex: rec.update(status='error', error=f'{type(ex).__name__}: {ex}'[:300])
                spent = Decimal(runner.ledger.summary()['total_committed_usd']) - before
                cap.settle(spent if rec['status'] == 'ok' else max(spent, RES), RES); rec['cost'] = str(spent)
        rec['content'] = content[:4000]; log.write(json.dumps(rec, ensure_ascii=False) + '\n'); log.flush()
        if rec['status'] != 'ok': raise RuntimeError(f"{qid} {kind}: {rec['status']} {rec.get('error', '')[:120]}")
        return content

    for q in a.ids.split(','):
        outf = wd / f'{q}.json'
        if a.generate_only:
            gf = OUT / 'gen' / f'{q}.json'; gf.parent.mkdir(exist_ok=True)
            if gf.exists(): continue
            r = rows[q]; base = {k: v for k, v in r['request'].items() if k in ('model', 'max_tokens', 'stream', 'usage', 'reasoning', 'provider')}
            unit = r['unit']; question = r['question'] + (f' (answer unit: {unit})' if unit and unit != 'is_blank' else '')
            item = {'question': question, 'contexts': passages(r['request']['messages'][1]['content'])}
            try:
                raw = call(q, 'candidate', get_query_candidate([item], 0, len(item['contexts'])), base)
                json.dump({'qid': q, 'raw': raw, 'candidates': post_process_candidate([[raw]])[0]}, open(gf, 'w'), indent=1, ensure_ascii=False); print(q, 'generated', flush=True)
            except RuntimeError as ex: print(q, 'gen failed', ex, flush=True)
            if state['cap']: break
            continue
        if outf.exists(): continue
        (wd / f'{q}.failed.json').unlink(missing_ok=True)
        r = rows[q]; unit = r['unit']; base = {k: v for k, v in r['request'].items() if k in ('model', 'max_tokens', 'stream', 'usage', 'reasoning', 'provider')}
        question = r['question'] + (f' (answer unit: {unit})' if unit and unit != 'is_blank' else '')
        item = {'question': question, 'contexts': passages(r['request']['messages'][1]['content'])}; ds = [item]; n = len(item['contexts'])
        hist = str(r['prediction'].get('answer_value'))
        try:
            native_dir = next((d for d in HERE.glob(f'worker_*/{q}') if (d / 'candidates.json').exists()), None)
            if q in frozen:
                sure_c, old_s = [], {}
            elif native_dir is not None:
                sure_c = post_process_candidate(json.load(open(native_dir / 'candidates.json')))[0]
                old_s = {c: json.load(open(native_dir / f'summary{i + 1}.json'))[0] for i, c in enumerate(sure_c[:2])}
            elif a.generate:
                raw = call(q, 'candidate', get_query_candidate(ds, 0, n), base); sure_c = post_process_candidate([[raw]])[0]; old_s = {}
            else:
                continue
            sure_c = [c for c in sure_c if c and c != 'N/A'][:2]
            pool, texts = ([], []) if hist == 'is_blank' else ([hist], [hist])
            if q in frozen: pool, texts = list(frozen[q]['pool']), list(frozen[q]['pool'])
            if q in frozen:                                   # frozen pools: normalise, then re-deduplicate (historical stays first)
                pool2 = []
                for v in pool:
                    v = prod_norm(r, v)
                    if not any(same(v, p, unit) for p in pool2): pool2.append(v)
                pool, texts = pool2, list(pool2)
            for c in sure_c:
                v = prod_norm(r, to_value(c, unit))
                if not any(same(v, p, unit) for p in pool): pool.append(v); texts.append(c.strip())
            rec = {'qid': q, 'historical': hist, 'historical_ref': r['prediction'].get('ref_id'), 'sure_candidates': sure_c, 'pool': pool, 'pool_texts': texts}
            k = len(pool)
            if k >= 2:
                ch = [texts]
                nat = [None] * k if not (ARMS & {'S1', 'S2'}) else [old_s[t] if t in old_s and old_s[t] != 'N/A' else call(q, 'summary_native', gen_summary_mcq(ds, ch, 0, i, n), base) for i, t in enumerate(texts)]
                pp = [call(q, 'summary_pp', gen_summary_mcq(ds, ch, 0, i, n).split('\n\nYour job is', 1)[0] + '\n\n' + SUMMARY_PP +
                           f"\n\nQuestion: {question}\nChoices:{convert_choices_to_texts(texts)}\nPrediction:({chr(97 + i)}) {t}\nPassage: ", base) for i, t in enumerate(texts)]
                v1 = v2 = None
                if 'S1' in ARMS:
                  v1 = [call(q, 'verify_native', verification(item, t, s), base) for t, s in zip(texts, nat)]
                if 'S2' in ARMS:
                  v2 = [call(q, 'verify_qc', VERIFY_QC.format(q=question, unit=unit, pred=t, passage=s), base) for t, s in zip(texts, nat)]
                v3 = [call(q, 'verify_qc', VERIFY_QC.format(q=question, unit=unit, pred=t, passage=s), base) for t, s in zip(texts, pp)]
                arms = {}
                for arm, summ, ver, qc in [x for x in (('S1', nat, v1, False), ('S2', nat, v2, True), ('S3', pp, v3, True)) if x[0] in ARMS]:
                    ranks, raw = {}, {}
                    for i, j in itertools.combinations(range(k), 2):
                        if qc:
                            f = lambda x, y: RANK_QC.format(c1=texts[x], p1=summ[x], c2=texts[y], p2=summ[y], q=question, unit=unit)
                        else:
                            f = lambda x, y: ranking_summary(item, summ[x], summ[y])
                        a1 = call(q, f'rank_{arm}', f(i, j), base); a2 = call(q, f'rank_{arm}', f(j, i), base)
                        ranks[(i, j)] = rank_vec(a1, a2); raw[f'{i}-{j}'] = [a1.strip()[:80], a2.strip()[:80]]
                    sel, score = select(k, ver, ranks)
                    vis = set(re.findall(r'\[ref_id=([A-Za-z0-9_.-]+)', r['request']['messages'][1]['content']))
                    if sel == 0 and pool[0] == hist: ref = r['prediction'].get('ref_id')
                    else:                                     # FIX: production citation grounding for a non-historical selection
                        cited = [x for x in dict.fromkeys(re.findall(r'\[([A-Za-z0-9_.-]+)\]', pp[sel])) if x in vis] or parse_ref_id_list(r['prediction'].get('ref_id'))
                        ref = validate_and_ground_citations({'answer_value': pool[sel], 'ref_id': cited, 'answer': pool[sel], 'explanation': ''}, visible_refs=vis, metadata_index=meta)[0].get('ref_id')
                    arms[arm] = {'selected': sel, 'value': pool[sel], 'ref_id': ref, 'score': score, 'verdicts': [v.strip()[:40] for v in ver], 'ranks_raw': raw,
                                 'ranks': {f'{i}-{j}': v for (i, j), v in ranks.items()}}
                rec.update(summaries_native=nat, summaries_pp=pp, arms=arms)
            rec['status'] = 'completed'
        except RuntimeError as ex:
            rec = {'qid': q, 'status': 'failed', 'error': str(ex)}
        json.dump(rec, open(outf if rec['status'] == 'completed' else wd / f'{q}.failed.json', 'w'), indent=1, ensure_ascii=False)
        print(q, rec['status'], rec.get('pool'), {k_: v['value'] for k_, v in rec.get('arms', {}).items()}, flush=True)
        if state['cap']: break


if __name__ == '__main__':
    main(sys.argv[1:])
