"""Like ab_launch.py, plus planner replay: a planner / planner_p1 request whose exact body equals a saved, settled Phase 2 request is answered from
that saved response (an authenticated completed paid call is replayed, never repeated). Everything else goes to the real transport.
Replays are logged to ab_run2/replayed.jsonl so real spend = ledger spend - replayed cost. The key value is never printed."""
import os, sys, json, copy
sys.path.insert(0, '.')
from repro.stage15.stage15_runner import _load_openrouter_key
os.environ['OPENROUTER_API_KEY'] = _load_openrouter_key()
import repro.cp_runtime.run_profile as rp
SAVED = {}
for l in open('outputs/research/phase2_live_eval_20261201/run/requests.jsonl'):
    r = json.loads(l)
    if r['stage'] in ('planner', 'planner_p1'): SAVED[json.dumps(r['request'], sort_keys=True)] = r
OUT = 'outputs/research/phase2_failure_analysis_20261202/intervention_a/ab_run2/'
real = rp.http_transport
def wrapped(key):
    send = real(key)
    def transport(body):
        k = json.dumps(body, sort_keys=True)
        if k in SAVED:
            r = SAVED[k]; os.makedirs(OUT, exist_ok=True)
            with open(OUT + 'replayed.jsonl', 'a') as f: f.write(json.dumps({'stage': r['stage'], 'question_id': r['question_id'], 'request_sha256': r['request_sha256'], 'cost_usd': r['cost_usd']}) + '\n')
            return copy.deepcopy(r['response'])
        return send(body)
    return transport
rp.http_transport = wrapped
sys.exit(rp.main(sys.argv[1:]))
