"""Verify the frozen 0.904 submission (offline, no API). Exit code 0 = intact."""
import csv, hashlib, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FINAL = ROOT / "frozen/submission_final_20261203/submission_final.csv"
BASE = ROOT / "frozen/submission_evidence_completion_20261203/submission_evidence_completion.csv"
FINAL_SHA = "d7673bcdd9ffc4474a2c924678097ae1a99fcc73ae6b0847e299fc322ec66e28"
BASE_SHA = "15a974904b37573dc466b2f0adf460a6274677462003ed086bac9fe0048eac69"
EXPECTED_CHANGES = {("q077", "answer_value"), ("q495", "answer_value")}


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def rows(p: Path):
    with p.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def verify() -> list[str]:
    errs = []
    if sha(FINAL) != FINAL_SHA:
        errs.append("final sha mismatch")
    if sha(BASE) != BASE_SHA:
        errs.append("base sha mismatch")
    f, b = rows(FINAL), rows(BASE)
    if len(f) != 317 or len(b) != 317:
        errs.append(f"row count {len(f)}/{len(b)}")
    ids = [r["id"] for r in f]
    if len(set(ids)) != len(ids):
        errs.append("duplicate ids")
    if ids != [r["id"] for r in b]:
        errs.append("id order differs from base")
    if any(not r["answer_value"] or not r["ref_id"] for r in f):
        errs.append("empty answer_value/ref_id")
    diff = {(x["id"], k) for x, y in zip(f, b) for k in x if x[k] != y.get(k)}
    if diff != EXPECTED_CHANGES:
        errs.append(f"unexpected diff vs base: {sorted(diff)}")
    return errs


if __name__ == "__main__":
    e = verify()
    print("OK: submission_final.csv intact, sha256 " + FINAL_SHA if not e else "FAIL: " + "; ".join(e))
    sys.exit(1 if e else 0)
