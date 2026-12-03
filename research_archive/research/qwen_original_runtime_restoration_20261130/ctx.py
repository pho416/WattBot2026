import sys,gzip,json
sys.path[:0]=['.','outputs/research/qwen_continuous_signal_audit_20261129']
from offline_policy import _parse_main
def frozen():
    fr={}
    for l in gzip.open('outputs/research/cp_full60_stability_prep_20261128/FROZEN_60_PINNED_REQUESTS.jsonl.gz','rt'):
        r=json.loads(l);fr[r['question_id']]=r
    return fr
