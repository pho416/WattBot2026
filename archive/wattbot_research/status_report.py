"""Reconcile human-readable run status from immutable machine receipts.

This utility never changes checkpoints, predictions, budgets, or receipts. It is
safe to run after a process has stopped or when a human report may be stale.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import tempfile

from wattbot.contracts import ContractError

MARKER = "<!-- wattbot-terminal-status -->"


def _read(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def _hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def reconcile(output: Path) -> str:
    """Write RESULT.md from progress/checkpoint/receipt truth, preserving history."""
    output = Path(output)
    progress_path = output / "progress.json"
    checkpoint_path = output / "checkpoint_hashes.json"
    if not progress_path.is_file() or not checkpoint_path.is_file():
        raise ContractError("Progress and checkpoint hashes are required to reconcile status")
    progress = _read(progress_path)
    hashes = _read(checkpoint_path)
    if not isinstance(progress, dict) or progress.get("state") not in {
            "running", "complete", "blocked"} or not isinstance(hashes, dict):
        raise ContractError("Malformed run progress or checkpoint manifest")
    for identifier, expected in hashes.items():
        checkpoint = output / "questions" / f"{identifier}.json"
        if not checkpoint.is_file() or _hash(checkpoint) != expected:
            raise ContractError(f"Checkpoint hash mismatch: {identifier}")

    receipt_path = output / "smoke_receipt.json"
    receipt = _read(receipt_path) if receipt_path.is_file() else None
    if progress["state"] == "complete" and receipt is not None:
        if receipt.get("actual_end_to_end_inference") is not True:
            raise ContractError("Complete smoke receipt does not attest to actual inference")
        ids = receipt.get("question_ids")
        if not isinstance(ids, list) or set(ids) != set(hashes):
            raise ContractError("Smoke receipt IDs do not match completed checkpoints")
        receipt_hashes = receipt.get("checkpoint_hashes")
        if receipt_hashes != hashes:
            raise ContractError("Smoke receipt checkpoint hashes disagree with manifest")
        if progress.get("completed") != len(ids):
            raise ContractError("Terminal progress count disagrees with smoke receipt")

    if progress["state"] == "complete":
        state = "COMPLETE"
        if receipt is None:
            detail = "No smoke receipt is present for this run."
        else:
            detail = ("Smoke gate PASSED." if receipt.get("passed") is True
                      else "Smoke gate FAILED; actual inference completed, but acceptance did not pass.")
    elif progress["state"] == "blocked":
        state = "BLOCKED"
        detail = str(progress.get("reason", "Run blocked; see progress.json."))
    else:
        state = "RUNNING"
        detail = "Run has not reached a terminal state."

    count = progress.get("completed", len(hashes))
    protocol_path = output / "protocol.json"
    protocol = _read(protocol_path) if protocol_path.is_file() else {}
    total = progress.get("total", len(protocol.get("question_ids", [])) or
                         progress.get("budget", {}).get("questions", "unknown"))
    lines = [MARKER, "# WattBot run status", "", f"**State:** {state}", "",
             f"**Checkpoints:** {count} completed; {total} total/authorized.", "",
             detail, "", f"Checkpoint manifest entries: {len(hashes)}."]
    if receipt is not None:
        lines += [f"Actual end-to-end inference: `{str(receipt.get('actual_end_to_end_inference')).lower()}`.",
                  f"Smoke receipt passed: `{str(receipt.get('passed')).lower()}`."]
    report = "\n".join(lines).rstrip() + "\n"

    target = output / "RESULT.md"
    prior = target.read_text(encoding="utf-8") if target.is_file() else ""
    history = ""
    if MARKER in prior:
        historical = prior.find("\n## Historical report text\n")
        if historical >= 0:
            history = prior[historical + 1:].rstrip() + "\n"
    elif prior:
        history = ("## Historical report text\n\n"
                   "The text below predates this reconciled terminal status and is retained for audit history.\n\n"
                   "<details><summary>Prior report</summary>\n\n" + prior.rstrip() +
                   "\n\n</details>\n")
    if history:
        report += "\n" + history
    fd, temporary = tempfile.mkstemp(prefix=".RESULT.", suffix=".tmp", dir=output)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as stream:
            stream.write(report)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, target)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="run output directory")
    args = parser.parse_args(argv)
    print(reconcile(args.output), end="")


if __name__ == "__main__":
    main()
