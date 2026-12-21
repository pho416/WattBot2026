"""Archive test suite: tests of the earlier stages and candidates kept under archive/.

Run from the repository root:  python -m pytest archive/tests   (archive/ and src/ are put on sys.path here)

Make the suite meaningful on a clean clone.

Many research tests read files that are not in Git: competition data under data/, indexes under indexes/, receipts
and native indexes under outputs/, model caches and pinned upstream checkouts (see docs/ASSET_MANIFEST.md and
docs/RESTORE.md). Others fail on a clean clone because the code changed after they were written.
tests/clean_clone_expectations.txt lists both kinds, one test per line, from a full run on a clean Linux clone:

    assets <node>   skipped unless --assets is given
    known  <node>   always run, reported as xfail (non-strict), so a fix shows up as XPASS

    python -m pytest              # clean-clone suite (what CI runs)
    python -m pytest --assets     # also run the asset tests, on a machine with the assets restored

Modules in COLLECT_TIME open asset files while being imported, so they are not imported without --assets.
"""
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).parent
ROOT = HERE.parents[1]
for _p in (ROOT / "archive", ROOT / "src", ROOT, ROOT / "tests"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

COLLECT_TIME = {
    "test_level1_matched_dispatch.py",
    "test_paired_pilot_scope.py",
}


def _expectations():
    assets, known = set(), {}
    for line in (HERE / "clean_clone_expectations.txt").read_text(encoding="utf-8").splitlines():
        line = line.split("#", 1)[0].strip()
        if not line:
            continue
        kind, node = line.split(None, 1)
        if kind == "assets":
            assets.add(node)
        elif kind == "known":
            known[node] = "fails on a clean clone; listed in tests/clean_clone_expectations.txt"
        else:
            raise ValueError(f"clean_clone_expectations.txt: unknown kind {kind!r}")
    return assets, known


ASSETS, KNOWN = _expectations()


def pytest_addoption(parser):
    parser.addoption("--assets", action="store_true", default=False,
                     help="also run tests that need data/, indexes/, outputs/ or other assets that are not in Git")


def pytest_configure(config):
    config.addinivalue_line("markers", "assets: needs files that are not in Git (see tests/conftest.py)")


def pytest_ignore_collect(collection_path, config):
    if not config.getoption("--assets") and collection_path.parent == HERE and collection_path.name in COLLECT_TIME:
        return True
    return None


def pytest_collection_modifyitems(config, items):
    run_assets = config.getoption("--assets")
    skip = pytest.mark.skip(reason="needs assets that are not in Git; run with --assets")
    for item in items:
        node = Path(item.nodeid.split("::", 1)[0]).as_posix()
        node = node if node.startswith("archive/tests/") else f"archive/tests/{node}"
        node += "::" + item.nodeid.split("::", 1)[1] if "::" in item.nodeid else ""
        if node in ASSETS:
            item.add_marker("assets")
            if not run_assets:
                item.add_marker(skip)
        elif node in KNOWN:
            item.add_marker(pytest.mark.xfail(reason=KNOWN[node], strict=False))
