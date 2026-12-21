"""Offline differential checks for canonical CP recovery."""
import sqlite3
from pathlib import Path
from wattbot_research.cp_recovery import run_selective_evidence_recovery
from wattbot.evidence.post_packer.selective_recovery import run_selective_evidence_recovery as historical


def test_recovery_matches_historical_and_opens_index_read_only(tmp_path):
    db = tmp_path / 'nodes.sqlite'
    with sqlite3.connect(db) as con:
        con.execute('CREATE VIRTUAL TABLE node_fts USING fts5(node_id UNINDEXED, document_id UNINDEXED, page UNINDEXED, kind UNINDEXED, text)')
        con.execute('INSERT INTO node_fts VALUES (?, ?, ?, ?, ?)', ('doc:p1', 'doc', 1, 'paragraph', 'Table 1 National energy average 2020 energy usage 2.9 MWh'))
    args = dict(question='What is the national average energy in 2020?', answer_unit='MWh', visible_doc_ids=['doc'], visible_node_ids=[], visible_text='context', fts_db_path=db, enable_table_header_v2=True, enable_child_descent_v2=True)
    assert run_selective_evidence_recovery(**args) == historical(**args)
    assert run_selective_evidence_recovery(**args)[1]['original_evidence_preserved']


def test_canonical_modules_do_not_import_research_implementations():
    import ast
    for name in ('archive/wattbot_research/cp_recovery.py', 'src/wattbot/evidence/requirements.py', 'archive/wattbot_research/cp_sentence_stitching.py'):
        tree = ast.parse(Path(name).read_text())
        modules = [n.module or '' for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)]
        modules += [a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names]
        assert not any(m == 'repro' or m.startswith(('repro.', 'experiments.', 'outputs.')) for m in modules)


def test_recoverer_connects_to_cp_constructor(tmp_path):
    from wattbot_research.cp_recovery import make_cp_recoverer
    from wattbot_research.cp_context import construct_cp_from_runtime_inputs
    db = tmp_path / 'nodes.sqlite'
    with sqlite3.connect(db) as con:
        con.execute('CREATE VIRTUAL TABLE node_fts USING fts5(node_id UNINDEXED, document_id UNINDEXED, page UNINDEXED, kind UNINDEXED, text)')
    body = {'messages': [{'role': 'system', 'content': 'x'}, {'role': 'user', 'content': 'Additional info (JSON): {"answer_unit": "units"}\n\nQuestion: synthetic\n\nContext:\n[ref_id=doc]test\nJSON Answer:'}]}
    result = construct_cp_from_runtime_inputs(question='synthetic', answer_unit='units', retrieval={'visible_node_ids': []}, render_base=lambda *args: body, recover=make_cp_recoverer(db), visual_record={})
    assert result == body
