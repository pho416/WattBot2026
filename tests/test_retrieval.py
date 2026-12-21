"""Fusion and table-window provenance regressions."""
import json
import re
import tempfile
import unittest
from pathlib import Path

from wattbot.retrieval.fusion import reciprocal_rank_fusion
from wattbot.retrieval.neural_context import passage_windows


def hit(cid, doc, score):
    return {"chunk_id": cid, "doc_id": doc, "score": score}


class Tokens:
    def encode(self, text, add_special_tokens=False, **kwargs):
        return text.split()

    def decode(self, ids, skip_special_tokens=True):
        return " ".join(ids)

    def __call__(self, text, **kwargs):
        return {"offset_mapping": [(m.start(), m.end()) for m in re.finditer(r"\S+", text)]}


class RetrievalTests(unittest.TestCase):
    def test_rrf_missing_hits_duplicates_and_ties(self):
        fused = reciprocal_rank_fusion([[hit("a", "d1", 500), hit("b", "d2", 1)],
                                       [hit("b", "d2", .8), hit("c", "d1", .7)]])
        self.assertEqual(fused[0]["chunk_id"], "b")
        self.assertAlmostEqual(fused[0]["score"], 1/61 + 1/62)
        self.assertEqual(fused[0]["source_ranks"], {"0": 2, "1": 1})
        duplicates = reciprocal_rank_fusion([[hit("a", "x", 1), hit("a", "x", 2)]])
        self.assertAlmostEqual(duplicates[0]["score"], 1/61)
        self.assertEqual(reciprocal_rank_fusion([[], []]), [])

    def test_table_headers_and_stable_source_mapping(self):
        chunk = {"chunk_id": "paper:c:123", "doc_id": "paper", "title": "Paper", "section_path": ["Paper", "Results"],
                 "content_type": "table", "text": "Caption here\n| Item | Energy |\n|---|---|\n" +
                 "".join(f"| row{i} | {i} watt hours per request in model experiments |\n" for i in range(30))}
        first = passage_windows(chunk, Tokens(), body_tokens=64)
        self.assertGreater(len(first), 1)
        self.assertEqual(first, passage_windows(chunk, Tokens(), body_tokens=64))
        self.assertEqual(len(first), len({w["window_id"] for w in first}))
        self.assertTrue(all(w["chunk_id"] == chunk["chunk_id"] for w in first))
        self.assertTrue(all("Caption here" in w["body"] and "| Item | Energy |" in w["body"] for w in first))
        self.assertEqual([int(n) for w in first for n in re.findall(r"row(\d+)", w["body"])], list(range(30)))



from wattbot.corpus.store import Corpus
from wattbot.contracts import QuestionPlan,Slot,RetrievedCandidates
from wattbot.retrieval.hybrid import TokenBudget, assemble, grouped_candidates


def structural_corpus():
    chunks=[]
    for i in range(5):
        chunks.append({'chunk_id':f'd:c{i}','doc_id':'d','section_id':'s','page_number':2,
            'content_type':'text','section_path':['Results'],'title':'Document',
            'source_bboxes':[[0,0,100,200]],'text':f'Original paragraph fragment {i}.'})
    chunks[3]['text']+=' Table 4 reports the operands.'
    chunks.append({'chunk_id':'d:table','doc_id':'d','section_id':'appendix','page_number':9,
        'content_type':'table','section_path':['Appendix'],'title':'Document',
        'source_bboxes':[[0,0,100,100]],'caption':'Table 4: Measurements',
        'text':'Table 4: Measurements\n| Device | Energy (kWh) |\n|---|---|\n| P | 7 |'})
    chunks.append({'chunk_id':'other:table','doc_id':'other','section_id':'appendix','page_number':9,
        'content_type':'table','section_path':[],'title':'Other',
        'source_bboxes':[[0,0,100,100]],'text':'Table 4: Other source. | P | 99 |'})
    return Corpus(chunks,{'d':{'source_sha256':'a'*64},'other':{'source_sha256':'b'*64}})


def test_parent_reconstruction_restores_nonadjacent_fragments_and_table():
    corpus=structural_corpus();seed=corpus.by_id['d:c3']
    plan=QuestionPlan('Which operands?','kWh','scalar',(Slot('s0','operands'),))
    hits=[seed,corpus.by_id['d:c4']]
    packets,trace=assemble(corpus,plan,RetrievedCandidates({'s0':hits,'original':hits}),TokenBudget(1000,str.split))
    assert [p.id for p in packets]==[f'd:c{i}' for i in range(5)]+['d:table']
    assert trace['context_groups'][0]['complete']
    # c0 is three fragments away: a +/- one-chunk window would omit it.
    assert corpus.order['d:c3']-corpus.order['d:c0']==3
    assert packets[-1].table and packets[-1].page==9
    for p in packets:
        assert p.text==corpus.by_id[p.id]['text']
        assert p.spans[0].text==p.text and p.source_sha256=='a'*64
    assert all(p.doc_id=='d' for p in packets)


def test_context_walk_is_match_then_parents_not_top_down_search():
    corpus=structural_corpus()
    nodes=corpus.get_context('d:c3',parent_depth=3)
    assert [corpus.nodes[n]['kind'] for n in nodes]==['chunk','source_group','section','document']
    group=nodes[1]
    assert corpus.get_context(group,parent_depth=0,child_depth=1)==[group]+[f'd:c{i}' for i in range(5)]


def test_query_frequency_does_not_count_sibling_or_duplicate_queries():
    corpus=structural_corpus()
    hits=[corpus.by_id['d:c3'],corpus.by_id['d:c4']]
    candidates=RetrievedCandidates({'original':hits,'s0':hits},{'queries':{'original':'same query','s0':'same query'}})
    groups=grouped_candidates(corpus,candidates)
    assert len(groups)==1
    assert groups[0]['query_ranks']=={'original':1}
    assert groups[0]['score']==1/61
    assert groups[0]['matched_chunks']==['d:c3','d:c4']


def test_incomplete_parent_is_explicit_and_never_fabricates_a_table_span():
    corpus=structural_corpus();hit=corpus.by_id['d:c3']
    plan=QuestionPlan('Which operands?','kWh','scalar',(Slot('s0','operands'),))
    packets,trace=assemble(corpus,plan,RetrievedCandidates({'s0':[hit]}),TokenBudget(1000,str.split),max_packets=3)
    assert len(packets)==3 and not trace['context_groups'][0]['complete']
    assert trace['omitted']
    assert all(p.text==corpus.by_id[p.id]['text'] for p in packets)
