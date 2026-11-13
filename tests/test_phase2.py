"""Run with: python -m unittest discover -s tests -p test_phase2.py."""
import json
import re
import tempfile
import unittest
from pathlib import Path

from wattbot.fusion import group_documents, reciprocal_rank_fusion, select_candidate_documents
from wattbot.neural_context import passage_windows
from wattbot.phase2 import development_rows


def hit(cid, doc, score):
    return {"chunk_id": cid, "doc_id": doc, "score": score}


class Tokens:
    def encode(self, text, add_special_tokens=False):
        return text.split()

    def decode(self, ids, skip_special_tokens=True):
        return " ".join(ids)

    def __call__(self, text, **kwargs):
        return {"offset_mapping": [(m.start(), m.end()) for m in re.finditer(r"\S+", text)]}


class Phase2Tests(unittest.TestCase):
    def test_rrf_missing_hits_duplicates_and_ties(self):
        fused = reciprocal_rank_fusion([[hit("a", "d1", 500), hit("b", "d2", 1)],
                                       [hit("b", "d2", .8), hit("c", "d1", .7)]])
        self.assertEqual(fused[0]["chunk_id"], "b")
        self.assertAlmostEqual(fused[0]["score"], 1/61 + 1/62)
        self.assertEqual(fused[0]["source_ranks"], {"0": 2, "1": 1})
        duplicates = reciprocal_rank_fusion([[hit("a", "x", 1), hit("a", "x", 2)]])
        self.assertAlmostEqual(duplicates[0]["score"], 1/61)
        self.assertEqual(reciprocal_rank_fusion([[], []]), [])

    def test_several_passages_per_paper_and_anchors(self):
        docs = group_documents([hit("a1", "a", 4), hit("a2", "a", 3), hit("b1", "b", 2)], 3)
        self.assertEqual(len(docs), 2)
        self.assertEqual([h["chunk_id"] for h in docs[0]["passages"]], ["a1", "a2"])
        selected = select_candidate_documents(docs, [hit("c1", "c", 1)], 2, 1)
        self.assertEqual(selected, ["c", "a"])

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

    def test_validation_rows_never_enter_experiment(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "split.json").write_text(json.dumps({"development": ["a"], "validation": ["b"]}))
            (root / "q.csv").write_text("id,question,ref_id\na,development,['x']\nb,validation,['y']\n")
            rows = development_rows(root / "q.csv", root / "split.json")
            self.assertEqual([r["id"] for r in rows], ["a"])


if __name__ == "__main__":
    unittest.main()
