# WattBot 2026 corpus downloader

Requires Python 3.10+; uses only Python standard library.

Windows PowerShell (from this folder):

```powershell
python download_corpus.py --dry-run
python download_corpus.py
```

Files are saved in `data/papers/`. The `manifest.csv` lists every document and its status; `failed_downloads.csv` tracks failures. Re-running skips existing PDFs/HTML. HTML pages are preserved as `.html` and require a separate extraction step. A successful download does NOT imply a PDF has been fully parsed or checked for meaningful content.

Be respectful of publisher rate limits and access terms. Some URLs may lead to landing pages, authentication walls, or unavailable content; the script does not attempt to bypass these restrictions.
