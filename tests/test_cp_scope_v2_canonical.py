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


def test_scope_v21_is_opt_in_idempotent_and_keeps_v2_text_intact():
    from wattbot.cp_scope_v2 import make_scope_v2_request, make_scope_v21_request, SCOPE_V21_ADDENDUM
    req = {'messages': [{'role': 'system', 'content': 'S'}, {'role': 'user', 'content': 'U'}]}
    v2, v21 = make_scope_v2_request(req, enabled=True), make_scope_v21_request(req, enabled=True)
    assert make_scope_v21_request(req) == req
    assert v21['messages'][0]['content'].startswith(v2['messages'][0]['content']) and v21['messages'][0]['content'].endswith(SCOPE_V21_ADDENDUM)
    assert make_scope_v21_request(v21, enabled=True) == v21 and make_scope_v2_request(v21, enabled=True) == v21
