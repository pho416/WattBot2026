#!/usr/bin/env python3
"""Download WattBot sources with resume, light rate limiting and an audit manifest.
Python 3.10+; no third-party packages required.
"""
import argparse
import csv
import hashlib
import html
import json
import os
import re
import socket
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import Request, urlopen

USER_AGENT = 'WattBotResearchDownloader/1.0 (academic research; contact site owner for bulk access)'
MAX_BYTES = 120 * 1024 * 1024
lock = threading.Lock()
next_request = 0.0

def throttle(delay):
    global next_request
    with lock:
        now = time.monotonic()
        wait = max(0, next_request - now)
        next_request = max(now, next_request) + delay
    if wait:
        time.sleep(wait)

def extension_and_kind(first_bytes, content_type):
    head = first_bytes.lstrip()[:512].lower()
    if first_bytes[:1024].lstrip().startswith(b'%PDF-'):
        return '.pdf', 'pdf'
    if b'<html' in head or b'<!doctype html' in head or 'text/html' in content_type:
        return '.html', 'html'
    return '', 'unsupported'

def sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for b in iter(lambda: f.read(1024*1024), b''):
            h.update(b)
    return h.hexdigest()

def prior_file(folder, identifier):
    for ext in ('.pdf', '.html'):
        path = folder / (identifier + ext)
        if path.exists() and path.stat().st_size > 0:
            with path.open('rb') as f:
                prefix = f.read(1024)
            kind = extension_and_kind(prefix, 'text/html' if ext == '.html' else '')[1]
            if kind == ext[1:]:
                return path, kind
    return None, None

def get_one(row, output_dir, delay, retries, timeout, force):
    identifier = row['id'].strip()
    url = row['url'].strip()
    result = {'id': identifier, 'title': row.get('title', ''), 'url': url,
              'status': '', 'kind': '', 'file': '', 'bytes': '', 'sha256': '', 'error': ''}
    if not re.fullmatch(r'[a-zA-Z0-9_.-]+', identifier) or identifier in ('.', '..'):
        result.update(status='failed', error='Unsafe or invalid document id')
        return result
    parsed = urlparse(url)
    if parsed.scheme not in ('https', 'http') or not parsed.netloc:
        result.update(status='failed', error='Invalid URL')
        return result
    if not force:
        old, kind = prior_file(output_dir, identifier)
        if old:
            result.update(status='skipped', kind=kind, file=str(old),
                          bytes=old.stat().st_size, sha256=sha256(old))
            return result
    for attempt in range(retries + 1):
        temp = output_dir / (identifier + '.part')
        try:
            throttle(delay)
            req = Request(url, headers={'User-Agent': USER_AGENT, 'Accept': 'application/pdf,text/html;q=0.9,*/*;q=0.5'})
            with urlopen(req, timeout=timeout) as response, open(temp, 'wb') as dest:
                actual_url = response.geturl()
                if urlparse(actual_url).scheme not in ('http', 'https'):
                    raise ValueError('Unexpected redirect protocol')
                ct = response.headers.get('Content-Type', '').lower()
                total = 0
                first = b''
                while True:
                    chunk = response.read(1024*1024)
                    if not chunk:
                        break
                    total += len(chunk)
                    if total > MAX_BYTES:
                        raise ValueError('File exceeds 120 MiB safety limit')
                    if len(first) < 1024:
                        first += chunk[:1024-len(first)]
                    dest.write(chunk)
            ext, kind = extension_and_kind(first, ct)
            if kind == 'unsupported':
                raise ValueError(f'Unsupported response: content-type={ct}, prefix={first[:32]!r}')
            target = output_dir / (identifier + ext)
            os.replace(temp, target)
            result.update(status='downloaded', kind=kind, file=str(target),
                          bytes=target.stat().st_size, sha256=sha256(target))
            return result
        except (HTTPError, URLError, TimeoutError, socket.timeout, OSError, ValueError) as e:
            result['error'] = f'{type(e).__name__}: {e}'[:400]
            temp.unlink(missing_ok=True)
            if isinstance(e, HTTPError) and e.code in (401, 403, 404, 410):
                break
            if attempt < retries:
                time.sleep(min(2 ** attempt * 2, 20))
    result['status'] = 'failed'
    return result

def write_csv(path, rows, fields):
    with open(path, 'w', newline='', encoding='utf-8-sig') as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction='ignore')
        w.writeheader()
        w.writerows(rows)

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--metadata', default='data/raw/metadata.csv')
    p.add_argument('--out', default='data/papers')
    p.add_argument('--workers', type=int, default=3)
    p.add_argument('--delay', type=float, default=1.0, help='Minimum seconds between new requests, shared across workers')
    p.add_argument('--timeout', type=float, default=35.0)
    p.add_argument('--retries', type=int, default=2)
    p.add_argument('--force', action='store_true', help='Redownload existing files')
    p.add_argument('--dry-run', action='store_true', help='Validate metadata without network access')
    args = p.parse_args()
    if not (1 <= args.workers <= 8 and args.delay >= 0 and args.retries >= 0 and args.timeout > 0):
        p.error('Invalid worker/delay/retry/timeout settings')
    path = Path(args.metadata)
    with path.open(encoding='utf-8-sig', newline='') as f:
        rows = list(csv.DictReader(f))
    if not rows or not {'id', 'url', 'title'}.issubset(rows[0]):
        p.error('metadata.csv must contain id, url and title columns')
    ids = [r['id'].strip() for r in rows]
    if len(ids) != len(set(ids)):
        p.error('Duplicate IDs in metadata.csv')
    print(f'Metadata: {len(rows)} entries, {len(set(r["url"].strip() for r in rows))} distinct URLs')
    if args.dry_run:
        for r in rows:
            valid = urlparse(r['url']).scheme in ('http', 'https') and bool(urlparse(r['url']).netloc)
            if not valid:
                print(f'INVALID URL: {r["id"]}: {r["url"]}')
        print('Dry run complete; no downloads performed.')
        return
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    results = []
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = [pool.submit(get_one, r, out, args.delay, args.retries, args.timeout, args.force) for r in rows]
        for n, future in enumerate(as_completed(futures), 1):
            result = future.result()
            results.append(result)
            print(f'[{n}/{len(rows)}] {result["status"]:10} {result["id"]:30} {result["kind"]} {result["error"][:90]}', flush=True)
    results.sort(key=lambda r: ids.index(r['id']))
    fields = ['id', 'title', 'url', 'status', 'kind', 'file', 'bytes', 'sha256', 'error']
    write_csv(out / 'manifest.csv', results, fields)
    write_csv(out / 'failed_downloads.csv', [r for r in results if r['status'] == 'failed'], fields)
    counts = {status: sum(r['status'] == status for r in results) for status in ('downloaded', 'skipped', 'failed')}
    counts['pdf'] = sum(r['kind'] == 'pdf' for r in results)
    counts['html'] = sum(r['kind'] == 'html' for r in results)
    (out / 'summary.json').write_text(json.dumps(counts, indent=2), encoding='utf-8')
    print('Summary:', json.dumps(counts), '\nReports:', out / 'manifest.csv', 'and', out / 'failed_downloads.csv')

if __name__ == '__main__':
    main()
