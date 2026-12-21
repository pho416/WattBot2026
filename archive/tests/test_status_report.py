import json
import hashlib

import pytest

from wattbot.contracts import ContractError
from wattbot_research.status_report import reconcile


def _write(path, value):
    path.write_text(json.dumps(value), encoding="utf-8")


def test_terminal_report_overrides_and_preserves_preflight_snapshot(tmp_path):
    (tmp_path / "questions").mkdir()
    record = tmp_path / "questions" / "q1.json"
    record.write_text('{"status":"abstain"}', encoding="utf-8")
    sha = hashlib.sha256(record.read_bytes()).hexdigest()
    _write(tmp_path / "checkpoint_hashes.json", {"q1": sha})
    _write(tmp_path / "progress.json", {"state": "complete", "completed": 1,
        "budget": {"questions": 1}})
    _write(tmp_path / "smoke_receipt.json", {"actual_end_to_end_inference": True,
        "passed": False, "question_ids": ["q1"], "checkpoint_hashes": {"q1": sha}})
    old = "# Old preflight\n\nNOT RUN at preflight time."
    (tmp_path / "RESULT.md").write_text(old, encoding="utf-8")

    report = reconcile(tmp_path)

    assert "**State:** COMPLETE" in report
    assert "Smoke gate FAILED" in report
    assert "actual inference completed" in report
    assert "Historical report text" in report
    assert old in report
    assert json.loads((tmp_path / "progress.json").read_text())['state'] == 'complete'
    assert reconcile(tmp_path) == report


def test_report_rejects_receipt_checkpoint_disagreement(tmp_path):
    (tmp_path / "questions").mkdir()
    record = tmp_path / "questions" / "q1.json"
    record.write_text('{}', encoding="utf-8")
    sha = hashlib.sha256(record.read_bytes()).hexdigest()
    _write(tmp_path / "checkpoint_hashes.json", {"q1": sha})
    _write(tmp_path / "progress.json", {"state": "complete", "completed": 1})
    _write(tmp_path / "smoke_receipt.json", {"actual_end_to_end_inference": True,
        "passed": False, "question_ids": ["q1"], "checkpoint_hashes": {"q1": "wrong"}})

    with pytest.raises(ContractError, match="checkpoint hashes disagree"):
        reconcile(tmp_path)
