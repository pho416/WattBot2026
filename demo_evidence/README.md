# Evidence demo

Replays eight test questions step by step: question, search queries, retrieved documents, the cited PDF opened at the
right page, the highlighted evidence, the three samples and the final answer. The interface is in Vietnamese.

It is a replay, not a live run. The system samples each question 3 to 5 times and stops once three answers agree; all eight
questions shown here stopped after three. Queries, documents, samples and answers come from the frozen log of the submitted run.
The system cites documents, not passages: `build_demo.py` finds the highlighted passages again in the cited PDFs. The
last question has no supported answer, so its page only shows the closest figure in the corpus.

```bash
pip install pymupdf
python -m wattbot download --metadata frozen/corpus/metadata.csv   # skip if you already have the PDFs
python demo_evidence/build_demo.py --papers data/papers   # folder with the corpus PDFs, named <doc_id>.pdf
```

Then open `demo_evidence/index.html` in a browser; no server is needed. The build writes `data.js`, `pages/` and `pdf/`,
which Git ignores because they contain the papers. For the same reason this demo is not on GitHub Pages.

Keys: space plays or pauses, the arrow keys move one step, 1–8 jump to a question, H hides the control bar.
