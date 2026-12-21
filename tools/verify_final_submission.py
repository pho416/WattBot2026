"""Verify the frozen 0.904 submission (offline, no API). Exit code 0 = intact. Same check as ``wattbot verify``."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from wattbot.submission.verify import FINAL_SHA, verify  # noqa: E402

if __name__ == "__main__":
    e = verify()
    print("OK: submission_final.csv intact, sha256 " + FINAL_SHA if not e else "FAIL: " + "; ".join(e))
    sys.exit(1 if e else 0)
