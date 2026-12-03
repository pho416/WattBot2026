import hashlib, copy, json, math, pytest
from selective_promotion_policy_v2 import promote
sha = lambda s: hashlib.sha256(s.encode()).hexdigest()
Q = 'What is X?'
EXP = {'question_sha256': sha(Q), 'instruction_sha256': 'I', 'checkpoint': 'C'}

def wire(blocks, post=(), sep='\n', trail='', mid='', cue='JSON Answer:'):
    ctx = sep.join(blocks)
    s = (f"Rules\n\nQuestion: {Q}\n\nContext:\n{ctx}{trail}\n\nReturn STRICT JSON with keys.\n"
         + ''.join(f"\n{p}" for p in post) + f"\n\n{cue}")
    return {'model': 'm', 'messages': [{'role': 'system', 'content': 'S'}, {'role': 'user', 'content': s}]}

def blk(i, t='text'): return f"[ref_id=s{i}] {t} {i}\n---"
def sc(blocks, vals, **kw):
    return {k: dict({'score': v, 'evidence_sha256': sha(blocks[k]), **EXP}, **kw) for k, v in vals.items()}
def run(req, blocks, vals, **kw):
    return promote(req, scores=sc(blocks, vals), expected=EXP, enabled=True, allow_unverified_closure=True, **kw)
B = [blk(i) for i in range(5)]

def msg(r): return r['messages'][1]['content']

def test_default_off_returns_same_object_even_if_malformed():
    bad = {'messages': 'not even a list of dicts'}
    out, rep = promote(bad); assert out is bad and not rep['enabled']
    r = wire(B); out, _ = promote(r, scores={0: {'score': 'x'}}); assert out is r

def test_promotes_stable_and_exact():
    r = wire(B); out, rep = run(r, B, {0: -1.0, 1: 2.0, 2: 0.0, 3: 0.5, 4: -3.0})
    assert rep['promoted'] == [1, 3] and rep['order'] == [1, 3, 0, 2, 4]
    m = msg(out); assert m.index('s1') < m.index('s3') < m.index('s0') < m.index('s2') < m.index('s4')
    assert len(m) == len(msg(r)) and m.endswith('JSON Answer:')

def test_threshold_is_strict_positive():
    r = wire(B); out, rep = run(r, B, {i: 0.0 for i in range(5)}); assert out is r and not rep['changed']

def test_requires_closure_acknowledgement():
    r = wire(B); out, rep = promote(r, scores=sc(B, {1: 1.0}), expected=EXP, enabled=True)
    assert out is r and rep['fail_closed'] == 'dependency_closure_unverified'

@pytest.mark.parametrize('cue_variant', ['none', 'two', 'embedded'])
def test_cue_problems_fail_closed(cue_variant):
    r = wire(B)
    s = msg(r)
    if cue_variant == 'none': s = s.replace('JSON Answer:', 'Answer:')
    if cue_variant == 'two': s = s + ' JSON Answer:'
    if cue_variant == 'embedded': s = s.replace('text 2', 'text JSON Answer: 2')
    r['messages'][1]['content'] = s
    out, rep = run(r, B, {1: 5.0}); assert out is r and rep['fail_closed']

def test_embedded_source_tag_fails_closed():
    b = list(B); b[2] = '[ref_id=s2] see [ref_id=zz] inside\n---'
    r = wire(b); r['messages'][1]['content'] = msg(r)
    out, rep = run(r, b, {1: 5.0}); assert out is r and rep['fail_closed']

def test_duplicate_source_ids_and_duplicate_evidence_multiplicity():
    b = [blk(0), blk(0), blk(1), blk(0)]  # identical text x3
    r = wire(b); out, rep = run(r, b, {2: 1.0})
    m = msg(out); assert m.count(blk(0)) == 3 and m.count(blk(1)) == 1 and rep['order'] == [2, 0, 1, 3]
    # duplicates are scored per occurrence, not per hash
    out, rep = run(r, b, {3: 1.0}); assert rep['order'] == [3, 0, 1, 2]

def test_non_evidence_between_blocks_and_trailing_stay_fixed():
    b = [blk(0), blk(1), blk(2)]
    r = wire(b, sep='\nNOTE not evidence\n', trail='\nTRAILING')
    # unmarked non-evidence between blocks cannot be separated from block content: fail closed
    out, rep = run(r, b, {2: 1.0}); assert out is r and rep['fail_closed'] == 'unrecognized_content_between_blocks_or_embedded_tag'
    # non-evidence after a closed-tag terminator is likewise unrecognised; pure newline runs are fixed slots
    r2 = wire(b, trail='\n\n\n'); out, rep = run(r2, b, {2: 1.0}); assert rep['order'] == [2, 0, 1] and msg(out).endswith('JSON Answer:')

def test_separator_bytes_identical_in_slots():
    b = [blk(0), blk(1), blk(2)]; r = wire(b, sep='\n\n\n')
    out, _ = run(r, b, {2: 1.0}); a = msg(r); m = msg(out)
    mask = lambda s: s.replace(b[0], 'B').replace(b[1], 'B').replace(b[2], 'B')
    assert mask(a) == mask(m)

def test_post_instruction_region_untouched_and_not_scored():
    post = ['[ref_id=p1] post one\n---', '[ref_id=p2] post two\n---']
    r = wire(B, post=post); out, rep = run(r, B, {4: 3.0})
    assert msg(out).split('Return STRICT JSON')[1] == msg(r).split('Return STRICT JSON')[1]
    out2, rep2 = promote(r, scores={5: {'score': 1.0}}, expected=EXP, enabled=True, allow_unverified_closure=True)
    assert out2 is r and rep2['fail_closed'] == 'score_occurrence_out_of_range'

def test_protected_and_atomic_groups():
    r = wire(B)
    out, rep = run(r, B, {1: 2.0, 3: 2.0}, protected=[1]); assert rep['promoted'] == [3]
    out, rep = run(r, B, {2: 2.0, 3: -5.0}, atomic_groups=[[2, 3]]); assert rep['order'] == [2, 3, 0, 1, 4]
    out, rep = run(r, B, {2: 2.0}, atomic_groups=[[2, 3]]); assert rep['promoted'] == []  # member unscored
    out, rep = promote(r, scores={}, expected=EXP, enabled=True, allow_unverified_closure=True, atomic_groups=[[1, 3]])
    assert rep['fail_closed'] == 'invalid_atomic_group'

@pytest.mark.parametrize('bad', [float('nan'), float('inf'), True, 'a', None])
def test_invalid_scores_fail_closed(bad):
    r = wire(B); s = sc(B, {1: 1.0}); s[1]['score'] = bad
    out, rep = promote(r, scores=s, expected=EXP, enabled=True, allow_unverified_closure=True)
    assert out is r and rep['fail_closed'] == 'invalid_score'

@pytest.mark.parametrize('field', ['evidence_sha256', 'question_sha256', 'instruction_sha256', 'checkpoint'])
def test_binding_mismatch_fails_closed(field):
    r = wire(B); s = sc(B, {1: 1.0}); s[1][field] = 'wrong'
    out, rep = promote(r, scores=s, expected=EXP, enabled=True, allow_unverified_closure=True)
    assert out is r and rep['fail_closed']

def test_missing_scores_allowed_unscored_never_promoted():
    r = wire(B); out, rep = run(r, B, {2: 1.0}); assert rep['promoted'] == [2] and rep['n_scored'] == 1

def test_observer_compat_same_structure_and_digest():
    from wattbot.common import digest
    from repro.post_oracle.evidence_prioritization_segmented import _segments, _TAG
    r = wire(B, post=['[ref_id=p1] p\n---']); out, _ = run(r, B, {3: 1.0}); a, b = msg(r), msg(out)
    assert out['messages'][0] == r['messages'][0] and out['model'] == r['model'] and set(out) == set(r)
    assert _segments(a) == _segments(b) and sorted(m.group(0) for m in _TAG.finditer(a)) == sorted(m.group(0) for m in _TAG.finditer(b))
    digest(out); json.dumps(out)
    assert msg(r) == msg(wire(B, post=['[ref_id=p1] p\n---']))  # input not mutated


def test_scope_binding_block_plus_separator():
    r = wire(B); a = sc(B, {1: 1.0}); a[1]['evidence_sha256'] = sha(B[1] + '\n'); a[1]['evidence_scope'] = 'block+following_separator'
    out, rep = promote(r, scores=a, expected=EXP, enabled=True, allow_unverified_closure=True); assert rep['promoted'] == [1]
    a[1]['evidence_scope'] = 'bogus'; out, rep = promote(r, scores=a, expected=EXP, enabled=True, allow_unverified_closure=True); assert out is r
