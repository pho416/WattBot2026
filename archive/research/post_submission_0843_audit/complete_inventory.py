"""Complete local source inventory and correct sandbox-only access observations."""
import ast
import csv
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent


def digest(path):
    import hashlib
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    local = json.loads((OUT / 'LOCAL_REPOSITORY_VERIFICATION.json').read_text())
    with (OUT / 'REFERENCE_REPOSITORY_INVENTORY.csv').open(newline='') as stream:
        reader = csv.DictReader(stream)
        fields = reader.fieldnames
        rows = list(reader)
    entries = [
        ('OpenScholar', 'https://github.com/AkariAsai/OpenScholar', '0e9b8fb912273d3dae39e593da86e4f6d3bf8de1',
         'Apache-2.0 local root license; snapshot has no Git history',
         'src/open_scholar.py', 'rerank_paragraphs_bge; OpenScholar.reranking_passages_cross_encoder',
         'Title/abstract/body cross-encoder ranking and citation index mapping; optional feedback retrieval',
         'No OpenScholar production instantiation; native Kohaku frequency aggregation is not this scorer',
         'Reusable ranking/mapping pattern; discard print/popularity bias; FlagEmbedding/Torch weights and scientific-report APIs are separate'),
        ('CRAG-in-KDD-Cup2024', 'https://github.com/USTCAGI/CRAG-in-KDD-Cup2024', 'df3fea49e365520124453de85b70063a634c4b4d',
         'No root license in local snapshot; copying not cleared',
         'models/model.py', 'retrieve; batch_generate_answer; get_reference',
         'Domain/dynamic routing over cached search_results with optional knowledge-graph context',
         'Not integrated in selected production; useful comparator for bounded routing only',
         'CRAG web-query/time/domain data contract differs from pinned scientific PDFs; dependencies/model/tokenizer stacks not installed'),
        ('WAG_BOT', 'https://github.com/pho416/WAG_BOT', '',
         'No local root license or Git history; source-copy permission unverified',
         'wattbot/reasoning.py', 'quote_supported; decimal_calculate',
         'Normalized source quote membership and bounded AST Decimal arithmetic',
         'WattBot already has source-bound JSON expressions and Decimal/dimension checks',
         'Not pretrained integration; NFKC/hyphen cleanup could alter source characters; no reason to replace current stronger unit/source contract'),
        ('pymupdf4llm', 'https://github.com/pymupdf/PyMuPDF4LLM', '',
         'AGPL-3.0 local LICENSE; commercial alternatives require separate confirmation',
         'pdf4llm/pdf4llm/__init__.py', 'package entrypoint; to_markdown used by WattBot parser',
         'PDF text/layout/table conversion; not learned chart reading or formula solving',
         'Current parsing.parse_corpus invokes installed PyMuPDF4LLM; upstream local snapshot is not proof of installed wheel equivalence',
         'Code/package/model licensing separate; no new full-corpus parse or install justified'),
        ('wattbot-2026', 'https://github.com/BensonAnalyst/wattbot-2026', '78d552437c33b8ee351b2e1e5cc06a67e02849d4',
         'MIT root local license; SHA is prior manifest attribution, not Git HEAD',
         'tests/test_pipeline.py', 'test_value_correct; test_citation_f1_and_clean_refusal; test_score_frame_perfect',
         'Competition schema/contract reference, not a trained RAG model',
         'Current official Score.py and strict CSV validator remain unchanged',
         'Do not inspect upstream hidden solutions or use benchmark tests as independent accuracy; no pretrained weights'),
    ]
    source_rows = []
    for name, url, sha, license_text, relative, functions, mechanism, current, limitations in entries:
        entry = next(row for row in local if row['name'] == name)
        path = Path(entry['directory']) / relative
        row = dict.fromkeys(fields, '')
        row.update(project=name, repository_url=url, commit_sha=sha, license=license_text,
            license_sha256=';'.join(entry['license_files'].values()), existing_source_location=entry['directory'],
            component_role=mechanism, actual_functions=functions, current_wattbot_mechanism=current,
            reuse_limitations=limitations, access_runtime_blockers='Source readable with escalation; no Git metadata; dependencies/weights not executed',
            verification_scope='Actual local files/license read; historical SHA explicitly attributed only; no trained model or accuracy claim')
        rows.append(row)
        tree = ast.parse(path.read_text(encoding='utf-8'))
        source_rows.append({'repository': name, 'source_path': str(path), 'source_sha256': digest(path),
            'symbols': [{'name': node.name, 'line': node.lineno} for node in ast.walk(tree)
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))],
            'declared_reusable_patterns': functions, 'bodies_reviewed': name in {'OpenScholar', 'CRAG-in-KDD-Cup2024', 'WAG_BOT'}})
    active = {}
    for key, folder in [('KohakuRAG', 'kohaku'), ('PaperQA public family', 'paperqa')]:
        path = ROOT / 'outputs/research/linux_migration_20261115/upstream' / folder
        sha = subprocess.check_output(['git', '-c', f'safe.directory={path}', '-C', str(path), 'rev-parse', 'HEAD'], text=True).strip()
        active[key] = {'path': str(path), 'head': sha, 'verified': True}
        row = next(row for row in rows if row['project'] == key)
        assert sha == row['commit_sha']
        row['existing_source_location'] = str(path)
        row['access_runtime_blockers'] = 'Active workspace upstream Git HEAD verified; sibling ref_repos snapshot lacks Git; no inference run during this audit'
        row['verification_scope'] += '; parent verifies actual active Git HEAD, not merely historical attribution'
    temporary = OUT / 'REFERENCE_REPOSITORY_INVENTORY.csv.tmp'
    with temporary.open('w', newline='', encoding='utf-8') as stream:
        writer = csv.DictWriter(stream, fields)
        writer.writeheader()
        writer.writerows(rows)
    temporary.replace(OUT / 'REFERENCE_REPOSITORY_INVENTORY.csv')
    with (OUT / 'ADDITIONAL_SOURCE_VERIFICATION.json').open('x') as stream:
        json.dump({'active_workspace_git_heads': active, 'additional_local_sources': source_rows,
            'no_clones': True, 'no_dependency_install': True, 'no_production_changes': True}, stream, indent=2)
    with (OUT / 'EXTERNAL_RAG_LITERATURE.md').open('a', encoding='utf-8') as stream:
        stream.write('\n## Final parent verification supplement\n\n'
            'The active workspace Kohaku and PaperQA folders have genuine Git HEADs '
            'matching f3d27c8d24616b75508795766355632640979e5b and '
            'c692d0dfeac4a0296599f7fe21a253a58b7ac12a respectively. The sibling '
            'ref_repos copies lack Git history; these two observations must not be conflated. '
            'ADDITIONAL_SOURCE_VERIFICATION.json records exact paths/source hashes. '
            'OpenScholar, CRAG, WAG_BOT, PyMuPDF4LLM and competition reference are now '
            'included in the complete inventory (12 repositories). No new clones or models.\n')
    print('Complete inventory: 12 repositories; active native source HEADs verified')


if __name__ == '__main__':
    main()
