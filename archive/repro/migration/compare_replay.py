"""Compare a GPU154 replay result with the Windows reference replay (stdlib only).

    python3 compare_replay.py <linux REPLAY_RESULT.json> repro/migration/reference_replays/windows_<set>.json

Every (question, configuration) request hash must be identical. This also covers the rows that have no archived
reference (A and BD_C2_F on the 16 untouched native20 questions), whose Windows hashes were recorded by the same tool
from the same committed code. Exit 1 on any difference or missing row.
"""
import json
import sys

new, ref = (json.load(open(p, encoding='utf-8')) for p in sys.argv[1:3])
a = {(r['question_id'], r['config']): r for r in new['rows']}
b = {(r['question_id'], r['config']): r for r in ref['rows']}
diff = [k for k in b if k in a and a[k]['request_sha256'] != b[k]['request_sha256']]
missing = sorted(set(b) - set(a))
extra = sorted(set(a) - set(b))
print(f"set={new['set']} rows={len(a)} reference_rows={len(b)} identical={len(b) - len(diff) - len(missing)}")
print(f"linux: {new.get('platform')} pymupdf={new.get('pymupdf')} torch={new.get('torch')} "
      f"transformers={new.get('transformers')} cache={new.get('extraction_cache_stats')}")
for k in diff:
    print('DIFFERENT', k, a[k]['request_sha256'][:16], '!=', b[k]['request_sha256'][:16], a[k]['status'])
for k in missing:
    print('MISSING  ', k)
for k in extra:
    print('EXTRA    ', k)
ok = not diff and not missing and new.get('passed') is True
print('RESULT', 'IDENTICAL TO WINDOWS REFERENCE' if ok else 'DIFFERENCES FOUND')
sys.exit(0 if ok else 1)
