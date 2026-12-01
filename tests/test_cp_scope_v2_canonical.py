import gzip,hashlib,json
from wattbot.cp_scope_v2 import make_scope_v2_request
from experiments.m1_scope_and_citation_v1.scope_prompt_v2 import make_scope_v2_request as historical


def test_scope_v2_matches_frozen_request_and_is_idempotent():
    path='outputs/research/cp_full60_stability_prep_20261128/FROZEN_60_PINNED_REQUESTS.jsonl.gz'
    with gzip.open(path,'rt') as stream:
        for line in stream:
            if '"q004"' in line:
                row=json.loads(line)
                if row.get('question_id')=='q004':break
        else:raise AssertionError('fixture unavailable')
    baseline=row['request']; result=make_scope_v2_request(baseline,enabled=True)
    assert result==historical(baseline,enabled=True)
    assert hashlib.sha256(result['messages'][0]['content'].encode()).hexdigest()=='78dc922cbc51563eb921211202ba3b54fcbe5ec7ebcd27c853d45957ac5b25f9'
    assert make_scope_v2_request(result,enabled=True)==result
    assert result['messages'][1:]==baseline['messages'][1:]
