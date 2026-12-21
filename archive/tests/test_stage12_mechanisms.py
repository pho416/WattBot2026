"""Focused tests for Stage 12 opt-in mechanisms O (anchor co-occurrence recall) and V (scoped figure ties)."""
import sqlite3
from types import SimpleNamespace

import pytest

from repro.stage12 import anchor_recall as ar
from wattbot.visual import figure_ties as ft
from wattbot.visual import figure_evidence as fe
from wattbot.evidence import c2_requests as c2
from wattbot.contracts import ContractError

CONTRACT = 'test contract'


def body(question, context):
    user = (f"Answer.\nQuestion: {question}\n\nContext:\n{context}" + c2.ANSWER_CONTRACT_MARKER + ' {"answer": ...}')
    return {'model': 'm/x', 'messages': [{'role': 'system', 'content': 'sys' + c2.SYSTEM_CONTRACT_PREFIX + CONTRACT},
                                         {'role': 'user', 'content': user}], 'max_tokens': 10}


def fts_db(nodes):
    db = sqlite3.connect(':memory:')
    db.execute("CREATE VIRTUAL TABLE node_fts USING fts5(node_id UNINDEXED, document_id UNINDEXED, page UNINDEXED, "
               "kind UNINDEXED, text, tokenize='unicode61')")
    db.executemany('INSERT INTO node_fts VALUES (?,?,?,?,?)', nodes)
    return db


class Store:
    def __init__(self, nodes, override=None):
        self.text = {n[0]: n[4] for n in nodes}
        self.override = override or {}

    def _sync_get_node(self, node_id):
        return SimpleNamespace(text=self.override.get(node_id, self.text[node_id]))


NODES = [
    ('docA:s1', 'docA', 1, 'sentence', 'Table: zephyr7 emitted 10 t; quasarx emitted 2 t.'),
    ('docA:p1', 'docA', 1, 'paragraph', 'Intro. Table: zephyr7 emitted 10 t; quasarx emitted 2 t. More text here.'),
    ('docB:s1', 'docB', 2, 'sentence', 'zephyr7 and quasarx were compared in another paper.'),
    ('docA:s2', 'docA', 3, 'sentence', 'zephyr7 alone.'),
]
Q = 'How many times larger are zephyr7 emissions than quasarx emissions?'


@pytest.fixture(autouse=True)
def rare(monkeypatch):
    monkeypatch.setattr(ar, 'DF_MAX', 4)  # zephyr7 occurs in 4 synthetic nodes


def test_inserts_most_specific_cooccurrence_node_from_cited_document_only():
    db, b = fts_db(NODES), body(Q, '---\n[ref_id=docA] unrelated text')
    out, rec = ar.apply(b, Q, fts=db, store=Store(NODES), task_contract=CONTRACT)
    assert rec['changed'] and [i['node_id'] for i in rec['inserted']] == ['docA:s1']  # p1 contains s1 -> deduped
    reasons = {c['node_id']: c['reason'] for c in rec['audit']['candidates']}
    assert reasons['docB:s1'] == 'document_not_cited_in_request'
    assert out['messages'][1]['content'].split(c2.ANSWER_CONTRACT_MARKER)[0].startswith(
        b['messages'][1]['content'].split(c2.ANSWER_CONTRACT_MARKER)[0])
    assert out['messages'][0] == b['messages'][0] and out['max_tokens'] == b['max_tokens']
    assert ar.apply(b, Q, fts=db, store=Store(NODES), task_contract=CONTRACT)[0] == out  # deterministic


def test_noop_when_fewer_than_two_rare_anchors_or_already_present():
    db = fts_db(NODES)
    b = body('What did zephyr7 emit?', '---\n[ref_id=docA] x')
    out, rec = ar.apply(b, 'What did zephyr7 emit?', fts=db, store=Store(NODES), task_contract=CONTRACT)
    assert out is b and not rec['changed'] and rec['audit']['decision'] == 'NO_OP_FEWER_THAN_2_RARE_ANCHORS'
    present = body(Q, '---\n[ref_id=docA] Table: zephyr7 emitted 10 t; quasarx emitted 2 t.')
    out, rec = ar.apply(present, Q, fts=db, store=Store(NODES), task_contract=CONTRACT)
    assert out is present and not rec['changed']


def test_byte_budget_and_text_authentication(monkeypatch):
    db, b = fts_db(NODES), body(Q, '---\n[ref_id=docA] x')
    monkeypatch.setattr(ar, 'SUPPLEMENT_BYTES', 10)
    out, rec = ar.apply(b, Q, fts=db, store=Store(NODES), task_contract=CONTRACT)
    assert out is b and not rec['changed']
    monkeypatch.setattr(ar, 'SUPPLEMENT_BYTES', 6000)
    with pytest.raises(ContractError):
        ar.apply(b, Q, fts=db, store=Store(NODES, {'docA:s1': 'tampered'}), task_contract=CONTRACT)


def rec(doc, fig, caption, unit='seconds', panel='Mixtral'):
    return fe.FigureEvidenceRecord(document_id=doc, source_sha256='h', physical_page=5, figure_label=fig,
                                   caption=caption, panel_title=panel, y_axis_title='Time (s)', unit=unit,
                                   rows=(('Sparse(bsz=1)', None, 1.5, 0.02, ()),), geometry_sha256=fig,
                                   extractor_sha256='e')


def run_v(monkeypatch, records, question='Total time of sparse Mixtral bsz 1 in seconds'):
    monkeypatch.setattr(fe, 'collect_records', lambda *a, **k: (records, []))
    b = body(question, '---\n[ref_id=xia] text')
    return b, ft.apply(b, question, 'seconds', [], root=None, parsed={'xia': {'metadata': {'title': 'T'}}},
                       sources={'xia': {'source_sha256': 'h'}}, task_contract=CONTRACT)


def test_two_way_scope_tie_inserts_both_with_captions(monkeypatch):
    r4, r5 = rec('xia', 'Fig. 4', 'Per-step stage breakdown.'), rec('xia', 'Fig. 5', 'Per-layer breakdown.')
    b, (out, receipt) = run_v(monkeypatch, [r4, r5])
    text = out['messages'][1]['content']
    assert receipt['policy'] == 'SCOPED_TIE_2' and receipt['changed']
    assert 'Figure scope: Per-step stage breakdown.' in text and 'Figure scope: Per-layer breakdown.' in text
    assert 'not printed in the source' in text


def test_three_way_tie_unit_conflict_and_absent_document_fail_closed(monkeypatch):
    recs = [rec('xia', f'Fig. {i}', f'cap {i}') for i in (4, 5, 6)]
    b, (out, receipt) = run_v(monkeypatch, recs)
    assert out is b and receipt['policy'] == 'ABSTAIN_TOO_MANY_TIED'
    b, (out, receipt) = run_v(monkeypatch, [rec('xia', 'Fig. 4', 'c', unit='percent')])
    assert out is b and not receipt['changed']
    with pytest.raises(ContractError):
        run_v(monkeypatch, [rec('other', 'Fig. 4', 'a'), rec('other', 'Fig. 5', 'b')])
