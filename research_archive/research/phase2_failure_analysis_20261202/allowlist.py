"""Explicit allowlist of exposed ids (Phase 2 cohort 60 + dev 59). Filters BEFORE any gold row is read into memory."""
import json, csv
ZT = set(json.load(open('outputs/research/stage18_preflight/stage18_0_20261127/STAGE18_HOLDOUT_ACCOUNTING.json'))['strictest_all_time_repository_audit_of_41_remaining']['strict_zero_touch_remaining_ids'])
COHORT = json.load(open('outputs/research/phase2_live_eval_20261201/COHORT_FROZEN.json'))['ids']
_dev = json.load(open('outputs/research/canonical_candidate_v2_59q_dev_20261201/COHORT.json'))
DEV = list(_dev['remaining_54']) + list(_dev['done_5'])   # never read the zero_touch_15 key
ALLOW = (set(COHORT) | set(DEV)) - ZT
assert not (ALLOW & ZT) and len(set(COHORT)) == 60 and len(set(DEV)) == 59, (len(set(COHORT)), len(set(DEV)))
def gold():
    out = {}
    for r in csv.DictReader(open('data/raw/train_QA.csv', encoding='utf-8-sig')):
        if r['id'] in ALLOW:
            out[r['id']] = r
    return out
