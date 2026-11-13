import pytest
from wattbot.common import reference_ids
from wattbot.evaluation import aggregate, evaluate, make_split, question_metrics
from wattbot.common import write_csv, write_jsonl
from wattbot.indexing import build_index


def test_reference_ids():
    assert reference_ids("['Patterson2021', 'jegham2025', 'patterson2021']") == ["jegham2025", "patterson2021"]
    assert reference_ids('["amazon2023"]') == ["amazon2023"]
    assert reference_ids("  luccioni2025c ") == ["luccioni2025c"]
    assert reference_ids("is_blank") == []
    with pytest.raises(ValueError):
        reference_ids("[__import__('os').system('bad')]")


def test_multiple_reference_metrics_and_duplicate_docs():
    m = question_metrics(["a", "b"], ["x", "a", "a", "z", "b"])
    assert m["mrr"] == 0.5
    assert m["recall@1"] == 0
    assert m["recall@5"] == 1
    assert m["precision@5"] == 0.4
    assert m["all_refs@5"] == 1
    partial = question_metrics(["a", "b"], ["a", "x"])
    assert partial["recall@1"] == 0.5
    assert partial["hit_rate@1"] == 1
    assert partial["all_refs@20"] == 0
    assert question_metrics(["gold"], [str(i) for i in range(25)] + ["gold"])["mrr"] == pytest.approx(1 / 26)


def test_no_reference_excluded_from_averages():
    a = aggregate([{"metrics": question_metrics([], ["a"]), "latency_ms": 2},
                   {"metrics": question_metrics(["a"], ["a"]), "latency_ms": 4}])
    assert a["citation_eligible_questions"] == 1
    assert a["recall@1"] == 1
    assert a["latency_ms_mean"] == 3


def test_split_label_independent_and_persistent(tmp_path):
    rows = [{"id": str(i), "question": f"question {i}", "ref_id": "a"} for i in range(20)]
    split = make_split(rows, tmp_path / "split.json")
    for row in rows:
        row["ref_id"] = "b"
    assert make_split(rows[::-1], tmp_path / "split.json") == split
    assert len(split["validation"]) == 4
    assert not set(split["validation"]) & set(split["development"])


def test_validation_rejects_changed_model(tmp_path):
    source = tmp_path / "chunks.jsonl"
    write_jsonl(source, [{"chunk_id": "a", "doc_id": "paper", "ref_id": "paper", "title": "Title",
                          "section_path": ["Results"], "section": "Results", "page_number": 1,
                          "text": "Energy consumption"}])
    first, second = tmp_path / "index1", tmp_path / "index2"
    build_index(source, first)
    build_index(source, second, k1=2)
    questions = tmp_path / "train.csv"
    write_csv(questions, [{"id": str(i), "question": "Energy consumption?", "ref_id": "['paper']", "Cohort": "2026"}
                          for i in range(10)])
    split = tmp_path / "split.json"
    evaluate(first, questions, tmp_path / "out", split, "validation")
    with pytest.raises(ValueError, match="Validation is locked"):
        evaluate(second, questions, tmp_path / "out", split, "validation")

