import hashlib,json,zipfile
from pathlib import Path
O=Path('outputs/research/cp_offline_review_20261128')

def test_saved_replay_keeps_answers_and_coverage():
    d=json.loads((O/'OFFLINE_REPLAY_RESULTS.json').read_text())
    assert len(d['citation_rows'])==60 and len(d['ensemble_rows'])==12
    assert all(x['answer_value_before']==x['answer_value_after'] for x in d['citation_rows'])
    assert all(set(x['union_refs'])>=set(x['cp_refs']) for x in d['citation_rows'])
    assert {x['qid'] for x in d['citation_rows'] if x['delta']<0}=={'q176'}

def test_review_package_integrity_and_counts():
    with zipfile.ZipFile(O/'CP_REVIEW_PACKAGE.zip') as z:
        manifest=json.loads(z.read('cp_review_package/MANIFEST.json'))
        assert manifest['matched_arms']==120 and manifest['native_exact_responses']==43 and manifest['crosspaper']==9
        for name,meta in manifest['files'].items():
            b=z.read('cp_review_package/'+name)
            assert len(b)==meta['bytes'] and hashlib.sha256(b).hexdigest()==meta['sha256']
        assert z.read('cp_review_package/Score.py')==Path('Score.py').read_bytes()
        assert len(z.read('cp_review_package/matched_predictions_120.jsonl').splitlines())==120
        assert len(z.read('cp_review_package/native_exact_responses_43.jsonl').splitlines())==43
