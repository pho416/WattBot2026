"""Stage 11A completion receipt: focused tests + frozen replay + new-question dry run.

Reads the two run receipts, runs only the focused/regression tests, and writes
outputs/research/stage11a_bd_c2_native/COMPLETION_RECEIPT.json (never overwrites).
"""
from __future__ import annotations

import json
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from wattbot.common import atomic_json, file_hash  # noqa: E402
from wattbot.contracts import ContractError  # noqa: E402

OUT = ROOT / "outputs/research/stage11a_bd_c2_native"
NEW_TESTS = ["tests/test_native_c2_challenger.py"]
REGRESSION_TESTS = [
    "tests/test_stage10a_evidence_recovery.py",
    "outputs/research/stage10a_mechanism_selection/final_replay/test_replay_integrity.py",
    "tests/test_stage8d_hybrid.py", "tests/test_stage8d_sources.py",
    "tests/test_stage9_answer_contract.py", "tests/test_stage9_b_bd_bf_native.py",
]
CODE = ["src/wattbot/evidence/c2_requests.py", "archive/repro/stage11a/prepare_frozen.py",
        "src/wattbot/native/new_question.py", "archive/repro/stage11a/finalize.py",
        "tests/test_native_c2_challenger.py"]


def run_pytest(paths):
    proc = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", *paths],
                          cwd=ROOT, capture_output=True, text=True)
    summary = (proc.stdout.strip().splitlines() or [""])[-1]
    count = lambda word: int(m.group(1)) if (m := re.search(rf"(\d+) {word}", summary)) else 0
    return {"command": ".step5-local-env\\Scripts\\python.exe -m pytest -q " + " ".join(paths),
            "exit_code": proc.returncode, "summary": summary,
            "passed": count("passed"), "failed": count("failed") + count("error")}


def main() -> int:
    target = OUT / "COMPLETION_RECEIPT.json"
    if target.exists():
        raise ContractError("Completion receipt already exists; never overwrite")
    frozen = json.loads((OUT / "frozen_replay/FROZEN_REPLAY_RECEIPT.json").read_text(encoding="utf-8"))
    new = json.loads((OUT / "new_question_dryrun/NEW_QUESTION_RECEIPT.json").read_text(encoding="utf-8"))
    tests = {"new": run_pytest(NEW_TESTS), "regression": run_pytest(REGRESSION_TESTS)}
    ok = (frozen["status"] == "STAGE11A_FROZEN_REPLAY_PASS" and frozen["matched"] == 24
          and new["status"] == "STAGE11A_NEW_QUESTION_DRYRUN_PASS" and not new["network_connection_attempts"]
          and all(t["exit_code"] == 0 and t["failed"] == 0 for t in tests.values()))
    receipt = {
        "schema": "wattbot-stage11a-completion-v1",
        "status": "STAGE11A_BD_C2_NATIVE_READY" if ok else "STAGE11A_BLOCKED",
        "arm": "BD_C2", "promotion": "NONE (opt-in challenger; production candidate untouched)",
        "frozen_replay": {k: frozen[k] for k in ("status", "questions", "matched", "mismatches", "changed_requests",
                                                 "snapshot_changed_requests", "deterministic_repeat",
                                                 "max_recovered_wire_bytes", "requests_sha256", "authority")},
        "frozen_requests": [{"question_id": r["question_id"], "physical_bd_ledger_sha256": r["physical_bd_ledger_sha256"],
                             "baseline": r["baseline"], "recovered": r["recovered"],
                             "stage10a_accounting_bytes": r["stage10a_accounting_bytes"],
                             "selected_source_spans": r["selected_source_spans"],
                             "baseline_evidence_preserved": r["checks"]["baseline_evidence_preserved"],
                             "answer_contract_preserved": r["checks"]["answer_contract_preserved"],
                             "match": r["match"]} for r in frozen["records"]],
        "new_question_dryrun": {"status": new["status"], "requests_sha256": new["requests_sha256"],
                                "network_connection_attempts": new["network_connection_attempts"],
                                "questions": [{k: q.get(k) for k in ("question_id", "status", "query_source",
                                                                     "error", "baseline", "recovered",
                                                                     "selected_source_spans", "checks", "passed")}
                                              for q in new["questions"]]},
        "tests": tests,
        "provider_calls": 0, "planner_calls": 0, "answer_calls": 0, "proof_calls": 0, "paid_inference": 0,
        "candidate_json_sha256": file_hash(ROOT / "configs/inference/candidate.json"),
        "code_sha256": {p: file_hash(ROOT / p) for p in CODE},
        "artifact_sha256": {str(p.relative_to(ROOT)).replace("\\", "/"): file_hash(p)
                            for p in sorted(OUT.rglob("*")) if p.is_file() and p != target},
    }
    atomic_json(target, receipt)
    print(json.dumps({"status": receipt["status"], "tests": tests}, indent=2))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
