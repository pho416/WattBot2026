"""Inspect and attempt the real pinned Kohaku import; never install imitations."""
from __future__ import annotations

import ast
import importlib
import importlib.metadata
import importlib.util
import os
from pathlib import Path
import sys
import tomllib

from wattbot.native.backbone_protocol import KOHAKU_COMMIT, reference_pin
from wattbot.common import file_hash
from wattbot.native.paperqa_agent import NativeTrace
from wattbot.storage import save
from wattbot.generation.llm_io import redact


def check(reference: Path, output: Path):
    reference_pin(reference, KOHAKU_COMMIT)
    output.mkdir(parents=True, exist_ok=False)
    project = tomllib.loads((reference / 'pyproject.toml').read_text(encoding='utf-8'))
    from packaging.requirements import Requirement
    requirements = []
    for raw in project['project']['dependencies']:
        req = Requirement(raw)
        try:
            version = importlib.metadata.version(req.name)
        except importlib.metadata.PackageNotFoundError:
            version = None
        requirements.append({'distribution': req.name, 'required': str(req.specifier),
            'installed': version, 'satisfies': version is not None and version in req.specifier})
    # Record exact source definitions separately from actual executed call events.
    source = []
    for relative in ('src/kohakurag/indexer.py', 'src/kohakurag/datastore.py',
                     'src/kohakurag/pipeline.py', 'src/kohakurag/embeddings.py',
                     'src/kohakurag/llm.py', 'src/kohakurag/parsers.py'):
        path = reference / relative
        tree = ast.parse(path.read_text(encoding='utf-8'))
        symbols = []
        for node in tree.body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                symbols.append({'function': node.name, 'line': node.lineno})
            elif isinstance(node, ast.ClassDef):
                symbols.extend({'function': node.name + '.' + n.name, 'line': n.lineno}
                    for n in node.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)))
        source.append({'file': relative, 'sha256': file_hash(path), 'static_symbols': symbols})
    trace = NativeTrace()
    old_profile = sys.getprofile()
    old_path = sys.path.copy()
    try:
        sys.path.insert(0, str(reference / 'src'))
        sys.setprofile(trace.profile)
        package = importlib.import_module('kohakurag')
        imported_from = str(Path(package.__file__).resolve())
        status = 'IMPORT_ONLY; models/index/provenance not yet validated'
        error = None
    except Exception as exc:
        imported_from = None
        status = 'BLOCKED'
        error = {'type': type(exc).__name__, 'message': redact(str(exc), os.environ.get('OPENROUTER_API_KEY', ''))}
    finally:
        sys.path[:] = old_path
        sys.setprofile(old_profile)
    result = {'schema': 1, 'upstream_commit': KOHAKU_COMMIT, 'status': status,
        'imported_from': imported_from, 'actual_import_error': error,
        'dependencies': requirements, 'source_definitions_not_execution': source,
        'trace': trace.receipt(), 'paid_api_calls': 0,
        'native_hierarchy_executed': False, 'native_retrieval_executed': False,
        'native_answer_executed': False, 'accuracy_measured': False,
        'license': {'declared': project['project']['license'],
                    'root_license_present': any((reference / n).is_file() for n in ('LICENSE', 'LICENSE.md', 'COPYING'))},
        'remaining_requirements': ['Native Jina assets/configuration',
            'Original document/section/paragraph/sentence hierarchy with page/source mapping',
            'Native KVault and BM25 indexes over all 122 original PDFs',
            'Native multi-query frequency/rank/context/recovery execution trace',
            'All model transports routed through the canonical shared budget',
            'Identical offline supporting-passage/operand/provenance comparison'],
        'replacement_policy': 'Do not substitute flat WattBot chunks, RRF, MiniLM or a fake kohakuvault module.'}
    save(output / 'native_runtime.json', result)
    return {'status': status, 'report': str(output / 'native_runtime.json'), 'paid_api_calls': 0}
