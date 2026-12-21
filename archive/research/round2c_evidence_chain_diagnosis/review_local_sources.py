"""Record local source provenance without importing upstream code."""
import hashlib
import json
from pathlib import Path
import subprocess


ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
REPOSITORIES = [
    ('FinQA', ROOT.parent / 'research_upstream/FinQA', 'MIT',
     ['LICENSE', 'code/generator/Convert.py', 'code/evaluate/evaluate.py', 'code/utils/general_utils.py']),
    ('TAGOP', ROOT.parent / 'research_upstream/TAT-QA', 'MIT',
     ['LICENSE', 'tag_op/tagop/modeling_tagop.py']),
    ('Kohaku', ROOT / 'outputs/research/linux_migration_20261115/upstream/kohaku', 'Apache-2.0 declared; root LICENSE absent',
     ['pyproject.toml', 'src/kohakurag/pipeline.py', 'src/kohakurag/datastore.py']),
    ('PaperQA', ROOT / 'outputs/research/linux_migration_20261115/upstream/paperqa', 'Apache-2.0',
     ['LICENSE', 'src/paperqa/docs.py', 'src/paperqa/llms.py']),
    ('OpenScholar', ROOT.parent / 'ref_repos/OpenScholar', 'Apache-2.0',
     ['LICENSE', 'src/open_scholar.py']),
]


def git(directory, *arguments):
    result = subprocess.run(['git', '-C', str(directory), *arguments], capture_output=True, text=True)
    return result.stdout.strip() if result.returncode == 0 else None


def main():
    records = []
    for name, directory, license_name, filenames in REPOSITORIES:
        has_git = (directory / '.git').exists()
        records.append({'name': name, 'path': str(directory),
                        'origin': git(directory, 'remote', 'get-url', 'origin') if has_git else 'https://github.com/allenai/OpenScholar (attributed local snapshot)',
                        'commit': git(directory, 'rev-parse', 'HEAD') if has_git else None,
                        'license': license_name, 'snapshot_without_git': not has_git,
                        'files': [{'path': filename, 'sha256': hashlib.sha256((directory / filename).read_bytes()).hexdigest(),
                                   'tracked_diff': git(directory, 'diff', '--numstat', 'HEAD', '--', filename) if has_git else None}
                                  for filename in filenames],
                        'source_review_only': True})
    (OUT / 'LOCAL_SOURCE_REVIEW_MANIFEST.json').write_text(json.dumps(records, indent=2) + '\n')
    print(json.dumps([{'name': record['name'], 'commit': record['commit'], 'license': record['license'],
                       'modified_review_files': [entry['path'] for entry in record['files'] if entry['tracked_diff']]}
                      for record in records], indent=2))


if __name__ == '__main__':
    main()
