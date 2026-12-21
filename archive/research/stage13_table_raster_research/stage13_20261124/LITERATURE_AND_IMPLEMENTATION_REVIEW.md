# Literature and implementation review (Stage 13)

## Verification levels
- **VERIFIED-PRIMARY:** read on the primary page (fetched 2026-11-24).
- **VERIFIED-CODE:** read in the installed source code.
- **UNVERIFIED:** an attribution I could not confirm because the page was blocked or unreadable. Treat these as background only.

## A. Lexical retrieval

| Method | Source | Status | Mechanism | Local implementation | Used in Stage 13 |
|---|---|---|---|---|---|
| SQLite FTS5 `bm25()` | sqlite.org/fts5.html §5.1.1 | VERIFIED-PRIMARY | k1 = 1.2 and b = 0.75 are "hard-coded"; better matches get "numerically smaller" values. unicode61 treats punctuation (incl. `-`, `.`) as separators | the BD_C2 sidecar (`stage8d_hybrid_evidence/.../authenticated_kohaku_nodes_fts5.sqlite`) | yes: re-implemented exactly and validated (`LEXICAL_AUDIT.json`) |
| BM25 variants (Robertson, ATIRE, BM25L, BM25+, Lucene) | bm25s README; Lù 2024, arXiv:2407.03618, "BM25S: Orders of magnitude faster lexical search via eager sparse scoring" | VERIFIED-PRIMARY (MIT; delta default 0.5); formulas VERIFIED-CODE (`bm25s/scoring.py` 0.3.16, citing Kamphuis et al. ECIR 2020) | BM25L and BM25+ lower-bound the term-frequency normalization so long documents are not over-penalized | bm25s 0.3.16 installed | formulas used verbatim in `repro/stage13/lexical_ranking.py` at default delta 0.5 |
| BM25L / BM25+ original papers (Lv & Zhai 2011) | DBLP | UNVERIFIED (site blocked automated access) | long-document over-penalization | — | cited only via bm25s/Kamphuis |
| Retrieval depth / candidate-pool expansion | standard practice | — | more raw candidates before fixed-budget selection | per-query `limit` in `run_offline.search_sidecar` | **experiment family R** |

## B. Candidate fusion and reranking
- **Reciprocal Rank Fusion:**
  - Score: Σ 1/(k + rank) with k = 60.
  - Already implemented in `stage8d_hybrid.aggregate_query_rankings` (per-query BM25 aggregation) and `reciprocal_rank_fusion`, VERIFIED-CODE.
  - The Cormack et al. SIGIR 2009 PDF could not be text-extracted, so the attribution is UNVERIFIED.
- **Dense/lexical fusion in BD:** `dense_preserving_union` keeps every dense node and appends BM25 nodes up to 128 candidates. VERIFIED-CODE.
- **Final selection:** `bounded_dense_preserving_union` re-sorts candidates by lexical *token overlap* with the question and planner queries, then packs greedily within 20,000 B / 16 spans. VERIFIED-CODE. This is a query-aware passage score, already present.
- **Cross-encoders / late interaction (ColBERT):** no local asset. They were not tested, because the depth experiment showed recall, not ranking among candidates, to be the binding constraint (see `TABLE_RETRIEVAL_VALIDATION.md`).

## C. Table-aware retrieval
- **TableRAG** (Chen et al., NeurIPS 2024, arXiv:2410.04739). VERIFIED-PRIMARY: "query expansion combined with schema and cell retrieval". No repository link on the abstract page.
  - It targets *million-token single tables* (spreadsheets), not small tables inside scientific PDFs.
  - In this corpus the q222 table is already one ~700-character text node containing both needed rows. TableRAG's schema/cell retrieval addresses a different bottleneck.
- **Existing WattBot capabilities (F_P):** header→cell row relations and atomic visual-subrow groups, VERIFIED-CODE (`structure_aware.py`). Stage 12 measured them as redundant with D_P raw table snippets.

## D. Raster chart understanding

| Family | Method | Source | Status | Requirements | Tested |
|---|---|---|---|---|---|
| 1. Classical | hue/value series segmentation + curve tracking (numpy/Pillow) | standard image processing; no OpenCV/OCR installed | implemented here (`repro/stage13/raster_classical.py`) | CPU, ms per image | yes |
| 2. Chart-to-table | **DePlot** (Liu et al., ACL Findings 2023, arXiv:2212.10505): "translates the image of a plot or chart to a linearized table" | arXiv + HF card | VERIFIED-PRIMARY; Apache-2.0; Pix2Struct, 0.3 B parameters; prompt "Generate underlying data table of the figure below:" | 1.13 GB weights; CPU feasible | yes: revision `6e76d62430da16986be3426bae32301fb9115397` |
| 2. | Pix2Struct / MatCha | DePlot backbone family | background | similar size | no (DePlot is the chart-to-table specialization) |
| 3. VLM | ChartGemma, Qwen2-VL, other general VLMs | not fetched | UNVERIFIED sizes (multi-GB) | GPU strongly preferred | no: documented as a GPU-server plan only (user approved DePlot only) |
