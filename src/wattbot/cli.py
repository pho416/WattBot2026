"""WattBot command line. Importing it never performs inference.

Offline (no API key, no GPU):
  wattbot finalize                 rebuild the submitted CSV from the frozen predictions and compare byte for byte
  wattbot verify                   check the frozen submission files against their SHA256

Corpus:
  wattbot download | parse | index

Pipeline (needs the restored assets; paid calls need --live, --i-authorize-paid-calls and OPENROUTER_API_KEY):
  wattbot ask ...                  one question, ids, a file or all questions (see wattbot ask --help)
  wattbot pipeline assemble-input | build | run ...
  wattbot submit prepare | run-shard | status | export ...      sharded run over all questions
  wattbot recover run | assemble ...                            evidence-completion pass over abstentions
  wattbot visual status | install | verify                      pinned visual (VLM) runtime
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

DELEGATED = {
    'ask': ('wattbot.ask', 'User-facing runner: one question, ids, a file or all questions'),
    'pipeline': ('wattbot.pipeline.run', 'Assemble inputs, build CP requests, or run the final pipeline'),
    'submit': ('wattbot.pipeline.sharded', 'Sharded run over all test questions, then CSV export'),
    'recover': ('wattbot.pipeline.evidence_completion_pass', 'Evidence-completion pass over abstentions, then assembly'),
    'visual': ('wattbot.visual.setup', 'Install or verify the pinned visual runtime'),
    'finalize': ('wattbot.submission.finalize', 'Rebuild the submitted CSV offline from the frozen predictions'),
}


def _delegate(command: str, argv: list[str]) -> int:
    import importlib
    module = importlib.import_module(DELEGATED[command][0])
    return int(module.main(argv) or 0)


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv and argv[0] in DELEGATED:              # these parse their own arguments
        return _delegate(argv[0], argv[1:])
    p = argparse.ArgumentParser(prog='wattbot', description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest='command', required=True)
    for name, (_, help_text) in DELEGATED.items():
        sub.add_parser(name, help=help_text, add_help=False)
    sub.add_parser('verify', help='Check the frozen submission files against their SHA256')
    s = sub.add_parser('download', help='Download the source corpus (PDFs)')
    s.add_argument('--metadata', default='data/raw/metadata.csv')
    s.add_argument('--out', default='data/papers')
    s.add_argument('--workers', type=int, default=3)
    s.add_argument('--delay', type=float, default=1.0)
    s.add_argument('--timeout', type=float, default=35.0)
    s.add_argument('--retries', type=int, default=2)
    s.add_argument('--force', action='store_true')
    s.add_argument('--dry-run', action='store_true')
    s = sub.add_parser('parse', help='Parse the PDFs into the structured corpus')
    s.add_argument('--metadata', type=Path, default=Path('data/raw/metadata.csv'))
    s.add_argument('--papers', type=Path, default=Path('data/papers'))
    s.add_argument('--output', type=Path, default=Path('data/processed'))
    s.add_argument('--chunk-size', type=int, default=400)
    s.add_argument('--limit', type=int)
    s = sub.add_parser('index', help='Build the BM25 index')
    s.add_argument('--chunks', type=Path, default=Path('data/processed/chunks.jsonl'))
    s.add_argument('--output', type=Path, default=Path('indexes/bm25'))
    args = p.parse_args(argv)
    if args.command == 'verify':
        from wattbot.submission.verify import verify
        errors = verify()
        print('OK: frozen submission intact' if not errors else '\n'.join(errors))
        return 1 if errors else 0
    if args.command == 'download':
        from wattbot.corpus.download import download
        download(args)
        return 0
    if args.command == 'parse':
        from wattbot.corpus.parsing import parse_corpus
        result = parse_corpus(args.metadata, args.papers, args.output, args.chunk_size, args.limit)
    else:
        from wattbot.corpus.indexing import build_index
        result = build_index(args.chunks, args.output)
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
