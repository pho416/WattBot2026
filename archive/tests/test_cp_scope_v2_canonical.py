import gzip,hashlib,json
from wattbot.generation.scope_prompt import make_scope_v2_request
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
    from wattbot.generation.scope_prompt import make_scope_v2_request, make_scope_v21_request, SCOPE_V21_ADDENDUM
    req = {'messages': [{'role': 'system', 'content': 'S'}, {'role': 'user', 'content': 'U'}]}
    v2, v21 = make_scope_v2_request(req, enabled=True), make_scope_v21_request(req, enabled=True)
    assert make_scope_v21_request(req) == req
    assert v21['messages'][0]['content'].startswith(v2['messages'][0]['content']) and v21['messages'][0]['content'].endswith(SCOPE_V21_ADDENDUM)
    assert make_scope_v21_request(v21, enabled=True) == v21 and make_scope_v2_request(v21, enabled=True) == v21


def test_scope_v3_replaces_the_whole_v2_block_and_leaves_v2_and_v21_untouched():
    from wattbot.generation.scope_prompt import make_scope_v2_request, make_scope_v21_request, make_scope_v3_request, SCOPE_V2_INSTRUCTIONS, SCOPE_V21_ADDENDUM, SCOPE_V3_INSTRUCTIONS
    base = {'messages': [{'role': 'system', 'content': 'BASELINE'}, {'role': 'user', 'content': 'U'}]}
    v2, v21 = make_scope_v2_request(base, enabled=True), make_scope_v21_request(base, enabled=True)
    assert v2['messages'][0]['content'] == 'BASELINE\n\n' + SCOPE_V2_INSTRUCTIONS
    assert v21['messages'][0]['content'] == 'BASELINE\n\n' + SCOPE_V2_INSTRUCTIONS + '\n\n' + SCOPE_V21_ADDENDUM
    for src in (base, v2, v21):
        out = make_scope_v3_request(src, enabled=True)['messages'][0]['content']
        assert out == 'BASELINE\n\n' + SCOPE_V3_INSTRUCTIONS and 'Scope and citation discipline' not in out and 'Evidence binding' not in out
    v3 = make_scope_v3_request(base, enabled=True)
    assert make_scope_v3_request(v3, enabled=True) == v3 and make_scope_v2_request(v3, enabled=True) == v3      # answer stage never stacks v2 on v3
    assert make_scope_v3_request(base) == base and SCOPE_V3_INSTRUCTIONS.startswith('Evidence-grounded answering:') and SCOPE_V3_INSTRUCTIONS.rstrip().endswith('Preserve the exact existing JSON contract.')
