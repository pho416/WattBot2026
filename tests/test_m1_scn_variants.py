import copy
import pytest
from repro.m1_scn.prompt_variants import apply_variant, instruction_block, INSTRUCTIONS

def sample():
    return {'model':'m','max_tokens':8192,'messages':[{'role':'system','content':'sys'}, {'role':'user','content':'Native reasoning rules\n\nAdditional info (JSON): {}\n\nQuestion: Q?\n\nContext:\n[ref_id=x] evidence\nReturn STRICT JSON\nJSON Answer:'}]}

def test_variants_are_opt_in_independent_insertions():
    baseline=sample(); original=copy.deepcopy(baseline)
    assert apply_variant(baseline,'A')==baseline
    for arm in INSTRUCTIONS:
        out=apply_variant(baseline,arm); msg=out['messages'][1]['content']
        assert msg.replace(instruction_block(arm),'',1)==baseline['messages'][1]['content']
        assert out['messages'][0]==baseline['messages'][0] and out['model']==baseline['model']
        assert all(other not in msg for a,other in INSTRUCTIONS.items() if a!=arm)
        assert msg.index(instruction_block(arm))<msg.index('Additional info (JSON):')<msg.index('[ref_id=x]')<msg.index('JSON Answer:')
    assert baseline==original

def test_fail_closed_on_non_native_or_combined_input():
    x=sample();x['messages'][1]['content']+=' trailing'
    with pytest.raises(ValueError):apply_variant(x,'M1_N')
    with pytest.raises(ValueError):apply_variant(sample(),'M1_S+M1_C')
    with pytest.raises(ValueError):apply_variant(apply_variant(sample(),'M1_S'),'M1_C')
    with pytest.raises(ValueError):apply_variant(apply_variant(sample(),'M1_S'),'M1_S')

def test_all_saved_cp_requests_keep_full_evidence_and_contract():
    import gzip
    import json
    from pathlib import Path
    from wattbot.common import digest
    root=Path(__file__).resolve().parents[1]
    directory=root/'outputs/research/post_oracle_cp_60q_prep_20261127'
    if not (directory/'CP_60Q_REQUESTS.jsonl.gz').exists():
        pytest.skip('saved CP requests unavailable')
    manifest=json.loads((directory/'CP_60Q_MANIFEST.json').read_text())
    req={r['canonical_sha256']:r['request'] for r in map(json.loads,gzip.open(directory/'CP_60Q_REQUESTS.jsonl.gz','rt'))}
    assert len(manifest['matched_rows'])==60
    for row in manifest['matched_rows']:
        base=req[row['cp_sha256']]; assert digest(base)==row['cp_sha256']
        for arm in INSTRUCTIONS:
            out=apply_variant(base,arm);msg=out['messages'][1]['content']
            assert msg.replace(instruction_block(arm),'',1)==base['messages'][1]['content']
            assert out['messages'][0]==base['messages'][0] and out['messages'][2:]==base['messages'][2:]
            assert {k:v for k,v in out.items() if k!='messages'}=={k:v for k,v in base.items() if k!='messages'}
            assert len(json.dumps(out,ensure_ascii=False).encode())<=256000
