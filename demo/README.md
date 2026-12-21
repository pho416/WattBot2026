# Answer explorer demo

Live at https://pho416.github.io/WattBot2026/, deployed by `.github/workflows/pages.yml` on every push to `main` that
touches `demo/` or the frozen submission.

A static page that lets you browse the 317 answers in the final 0.904 submission: search, filter by answer type or cited
source, and read each answer with its unit, explanation and linked sources. No API key, GPU or index is needed.

```bash
python demo/build_data.py          # rebuilds demo/data.json from frozen/
python -m http.server -d demo 8000 # then open http://127.0.0.1:8000
```

The page loads `data.json` with `fetch`, so it must be served over HTTP; opening `index.html` as a file will not work.
It shows the system's submitted answers, not gold labels. Asking new questions needs the live pipeline (`wattbot ask`).
