"""Split the suite into tests that run on a clean clone and tests that need local assets.

Many research tests read files that are not in Git: competition data under data/, indexes under indexes/,
and receipts, protocols and native indexes under outputs/ (see docs/ASSET_MANIFEST.md and docs/RESTORE.md).
On a clean clone those tests can only fail, so by default they are skipped and the run stays meaningful.

    python -m pytest              # clean-clone suite (what CI runs)
    python -m pytest --assets     # also run the asset tests, on a machine that has the assets restored

The files listed in ASSET_TESTS were identified by running the whole suite on a clean clone on Linux: every
failure in them was a missing data/, indexes/ or outputs/ file. Files in COLLECT_TIME read such files at
import, so they are not even imported unless --assets is given.
"""
from pathlib import Path

import pytest

HERE = Path(__file__).parent

# Test modules that open data/, indexes/ or outputs/ files while being imported.
COLLECT_TIME = {
    "test_level1_matched_dispatch.py",
    "test_paired_pilot_scope.py",
}

# Test modules with at least one test that needs data/, indexes/ or outputs/ files.
ASSET_TESTS = set()


def pytest_addoption(parser):
    parser.addoption("--assets", action="store_true", default=False,
                     help="also run tests that need data/, indexes/ or outputs/ assets (not in Git)")


def pytest_configure(config):
    config.addinivalue_line("markers", "assets: needs data/, indexes/ or outputs/ files that are not in Git")


def pytest_ignore_collect(collection_path, config):
    if config.getoption("--assets"):
        return None
    if collection_path.parent == HERE and collection_path.name in COLLECT_TIME:
        return True
    return None


def pytest_collection_modifyitems(config, items):
    run = config.getoption("--assets")
    skip = pytest.mark.skip(reason="needs local assets (data/, indexes/, outputs/); run with --assets")
    for item in items:
        if Path(str(item.fspath)).name in ASSET_TESTS:
            item.add_marker("assets")
            if not run:
                item.add_marker(skip)
