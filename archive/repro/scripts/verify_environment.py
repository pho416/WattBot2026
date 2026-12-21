"""Inspect installed package metadata and optional safe imports without inference."""
import argparse
import importlib
import importlib.metadata
import json
from pathlib import Path
import platform
import sys


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--imports', action='store_true')
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[3]
    sys.path.insert(0, str(root))
    names = ('pytest', 'pymupdf', 'numpy', 'pandas', 'torch', 'transformers',
             'sentence-transformers', 'faiss-cpu', 'openai', 'kohakuvault', 'litellm', 'paperqa')
    packages = {}
    for name in names:
        try:
            packages[name] = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            packages[name] = 'ABSENT'
    imported = []
    if args.imports:
        for name in ('wattbot.contracts', 'wattbot.evidence.question_requirements', 'wattbot.evidence.chains'):
            importlib.import_module(name)
            imported.append(name)
    print(json.dumps({'python': platform.python_version(), 'implementation': platform.python_implementation(),
        'platform': platform.system(), 'architecture': platform.machine(), 'packages': packages,
        'safe_imports': imported, 'model_or_provider_dispatch': 0}, indent=2))
    return 0 if sys.version_info >= (3, 11) else 1


if __name__ == '__main__':
    raise SystemExit(main())
