"""Read pinned public source for review only; never import or execute it."""
import ast
import hashlib
import json
from pathlib import Path
import urllib.request


ROOT = Path(__file__).resolve().parent
SOURCES = {
    'StonyBrookNLP/ircot': {
        'commit': '3c1820f698eea5eeddb4fba3c56b64c961e063e4',
        'paths': ['LICENSE', 'requirements.txt', 'commaqa/inference/ircot.py',
                  'base_configs/ircot_codex_hotpotqa.jsonnet'],
    },
    'OSU-NLP-Group/HippoRAG': {
        'commit': 'd5c8329422e0a0b834a15874545cb6a74b4f9b26',
        'paths': ['LICENSE', 'requirements.txt', 'src/hipporag/HippoRAG.py',
                  'src/hipporag/rerank.py', 'src/hipporag/information_extraction/openie_openai.py'],
    },
}


def read_url(url):
    request = urllib.request.Request(url, headers={'User-Agent': 'WattBot-source-review'})
    with urllib.request.urlopen(request, timeout=60) as response:
        return response.read()


def main():
    records = []
    for repository, specification in SOURCES.items():
        metadata = json.loads(read_url('https://api.github.com/repos/' + repository))
        commit = specification['commit']
        revision = json.loads(read_url('https://api.github.com/repos/' + repository + '/commits/' + commit))
        if revision['sha'] != commit:
            raise ValueError('Source revision mismatch')
        record = {'repository': repository, 'official_url': metadata['html_url'],
                  'commit': commit, 'license': metadata['license']['spdx_id'],
                  'review_only': True, 'cloned': False, 'files': []}
        for source_path in specification['paths']:
            url = 'https://raw.githubusercontent.com/' + repository + '/' + commit + '/' + source_path
            contents = read_url(url)
            destination = ROOT / 'public_source_review' / repository.split('/')[-1] / source_path
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(contents)
            entry = {'upstream_path': source_path, 'url': url,
                     'local_review_path': str(destination.relative_to(ROOT)),
                     'sha256': hashlib.sha256(contents).hexdigest(), 'symbols': []}
            if source_path.endswith('.py'):
                tree = ast.parse(contents)
                for node in ast.walk(tree):
                    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                        entry['symbols'].append({'name': node.name, 'line': node.lineno})
            record['files'].append(entry)
        records.append(record)
    output = {'public_source_review_only': True, 'repositories': records,
              'new_clones': [], 'installs': 0, 'weight_downloads': 0, 'paid_inference': 0,
              'IndexRAG': 'Not fetched: q222 requires a single available table, not bridge-fact indexing.'}
    (ROOT / 'PUBLIC_SOURCE_REVIEW_MANIFEST.json').write_text(json.dumps(output, indent=2) + '\n')
    print(json.dumps(output, indent=2))


if __name__ == '__main__':
    main()
