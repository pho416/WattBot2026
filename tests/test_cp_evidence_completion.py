import sqlite3

from wattbot.evidence import completion as ec

Q = 'How many gallons of water per year will the Beaver Dam Meta data center campus withdraw in 2024?'


def _req(blocks):
    ctx = '\n---\n'.join(f'[ref_id={r}] {t}' for r, t in blocks)
    return {'model': 'm', 'messages': [{'role': 'system', 'content': 'S'},
                                       {'role': 'user', 'content': f'Question: {Q}\n\nContext:\n{ctx}\n\nReturn STRICT JSON tail'}]}


def test_profile_and_gate_reject_year_conflict_and_unitless_precision():
    p = ec.profile(Q, 'gallons per year')
    assert p['numeric'] and 'gallon' in p['unit_forms'] and p['years'] == ['2024']
    good = ec.block_score('The Beaver Dam Meta campus will withdraw 1,200,000 gallons of water per year in 2024.', p)
    conflict = ec.block_score('The Beaver Dam Meta campus withdrew 900,000 gallons per year in 2019.', p)
    unitless = ec.block_score('Beaver Dam Meta data center campus construction began in 2024 with 300 workers.', p)
    assert ec.role_gate('precision', good, p) and not ec.role_gate('precision', conflict, p) and not ec.role_gate('recall', conflict, p)
    assert not ec.role_gate('precision', unitless, p) and ec.role_gate('recall', unitless, p)


def test_role_aware_admit_preserves_original_and_gates_distractors():
    p = ec.profile(Q, 'gallons per year')
    orig = _req([('a1', 'Unrelated original context about Beaver Dam that must stay first and verbatim.')])
    pool = _req([('b1', 'The Beaver Dam Meta campus will withdraw 1,200,000 gallons of water per year in 2024 according to the permit.'),
                 ('b2', 'In 2019 the Beaver Dam Meta campus withdrew 900,000 gallons per year from the municipal utility system.'),
                 ('a1', 'Unrelated original context about Beaver Dam that must stay first and verbatim.')])
    roles = {'precision': 'beaver dam gallons', 'recall': 'beaver dam water', 'skeptic': 'x', 'counterfactual': 'y'}
    out, rc = ec.role_aware_admit(orig, pool, roles, lambda ts: [[1.0, 0.0]] * len(ts), p)
    body = out['messages'][1]['content']
    assert body.startswith(orig['messages'][1]['content'].split('\n\nReturn STRICT JSON')[0].rstrip())
    assert [x['ref_id'] for x in rc['admitted']] == ['b1'] and '2019' not in body and body.endswith('Return STRICT JSON tail')


def test_source_local_docs_restricted_to_given_sources(tmp_path):
    db = tmp_path / 'fts.sqlite'
    c = sqlite3.connect(db)
    c.execute("CREATE VIRTUAL TABLE node_fts USING fts5(node_id, text, document_id, kind)")
    c.executemany('INSERT INTO node_fts VALUES (?,?,?,?)', [
        ('n1', 'Beaver Dam Meta campus withdraw 1,200,000 gallons per year 2024', 'newdoc', 'sentence'),
        ('n2', 'Beaver Dam Meta campus withdraw 5 gallons per year 2024', 'otherdoc', 'sentence')])
    c.commit(); c.close()
    p = ec.profile(Q, 'gallons per year')
    out, rc = ec.source_local_docs(_req([('a1', 'original')]), ['beaver dam withdraw gallons'], ['newdoc'], p, fts_db_path=db)
    assert rc['admitted_node_ids'] == ['n1'] and '[ref_id=newdoc]' in out['messages'][1]['content'] and 'otherdoc' not in out['messages'][1]['content']


def test_repair_request_schema_and_support_check():
    p = ec.profile(Q, 'gallons per year')
    body = ec.repair_query_request({'model': 'm', 'messages': []}, Q, p)
    assert body['reasoning'] == {'enabled': False} and 'Beaver Dam Meta' in body['messages'][0]['content']
    assert all(f'- {r}:' in body['messages'][1]['content'] for r in ('precision', 'recall', 'skeptic', 'counterfactual'))
    assert ec.parse_repair('{"precision": "a", "recall": ""}', Q)['recall'] == Q
    req = _req([('b1', 'The campus will withdraw 1.2 million gallons per year (1,200,000 gallons per year) in 2024.')])
    assert ec.evidence_support({'answer_value': '1200000', 'ref_id': ['b1']}, req, p)['supported']
    assert not ec.evidence_support({'answer_value': '7', 'ref_id': ['b1']}, req, p)['supported']
    assert not ec.evidence_support({'answer_value': 'is_blank', 'ref_id': 'is_blank'}, req, p)['supported']


def test_accept_recovered_numeric_gated_only():
    p = ec.profile(Q, 'gallons per year')
    req = _req([('b1', 'The Beaver Dam Meta campus will withdraw 1,200,000 gallons of water per year in 2024.'),
                ('c1', 'Another campus elsewhere withdraws 1,200,000 gallons of water per year in 2019.')])
    assert ec.accept_recovered({'answer_value': '1200000', 'ref_id': ['b1']}, req, p)['accept']
    assert not ec.accept_recovered({'answer_value': '1200000', 'ref_id': ['c1']}, req, p)['accept']        # year conflict / no entity
    cat = ec.profile('Which company operates the Beaver Dam campus?', 'is_blank')
    assert not ec.accept_recovered({'answer_value': 'Meta', 'ref_id': ['b1']}, req, cat)['accept']


def test_verify_answer_types():
    p = ec.profile(Q, 'gallons per year')
    req = _req([('b1', 'The Beaver Dam Meta campus will withdraw 1,200,000 gallons of water per year in 2024, up from 400,000 gallons.'),
                ('c1', 'Meta selected the Beaver Dam campus for its water access.')])
    assert ec.verify_answer({'answer_value': '1200000', 'ref_id': ['b1']}, req, p)['type'] == 'direct_numeric'
    v = ec.verify_answer({'answer_value': '3', 'ref_id': ['b1']}, req, p)
    assert v['verified'] and v['type'] == 'computed'                                   # 1,200,000 / 400,000
    assert not ec.verify_answer({'answer_value': '17', 'ref_id': ['b1']}, req, p)['verified']
    assert ec.verify_answer({'answer_value': '(1200000,400000)', 'ref_id': ['b1']}, req, p)['type'] == 'list'
    assert ec.verify_answer({'answer_value': 'Beaver Dam campus', 'ref_id': ['c1']}, req, p)['type'] == 'categorical'
    assert not ec.verify_answer({'answer_value': '1200000', 'ref_id': ['zz']}, req, p)['verified']


def test_api_receipt_schema_without_network(tmp_path, monkeypatch):
    import importlib.util, pathlib
    spec = importlib.util.spec_from_file_location('a1api', pathlib.Path(__file__).resolve().parents[1] / 'src/wattbot/visual/a1e0_api.py')
    api = importlib.util.module_from_spec(spec); spec.loader.exec_module(api)
    assert api._fence('```json\n{"a": 1}\n```') == {'a': 1} and api._fence('garbage') is None


def test_api_provider_reuses_only_same_question_receipts(tmp_path, monkeypatch):
    import hashlib, importlib.util, pathlib
    spec = importlib.util.spec_from_file_location('a1api2', pathlib.Path(__file__).resolve().parents[1] / 'src/wattbot/visual/a1e0_api.py')
    api = importlib.util.module_from_spec(spec); spec.loader.exec_module(api)
    tpl = tmp_path / 'tpl.txt'; tpl.write_text('Q: {question}', encoding='utf-8'); monkeypatch.setattr(api.lv, 'V6_PROMPT_TEMPLATE', tpl)
    q = 'What was the 2005 value?'
    own = hashlib.sha256(api.lv.V6_PROMPT_TEMPLATE.read_text(encoding='utf-8').format(question=q).encode()).hexdigest()
    fresh = []

    def fake_run(**kw):
        fresh.append(kw['question']); return 'FRESH', {'source': 'a1_e0_api_executed'}
    monkeypatch.setattr(api, 'run_a1_e0_api', fake_run)

    def provider(psha, trace):
        return api.make_provider(cached_provider=lambda c: ({'prompt_sha256': psha}, 'img', {}), question=q, cache_dir=tmp_path,
                                 root=tmp_path, send=None, cap=None, trace=trace)
    t1, t2 = [], []
    assert provider(own, t1)({'figure_id': 'f'})[0] == {'prompt_sha256': own} and t1[0]['source'] == 'historical_receipt_cache_hit'
    assert provider('0' * 64, t2)({'figure_id': 'f'}) == 'FRESH' and t2[0]['source'] == 'historical_receipt_other_question_skipped'
    assert fresh == [q]
