# Retrieval mechanism audit (BD_C2 lexical path)

Everything below was read from code (VERIFIED-CODE) or measured in this stage. File references are to the pinned sources.

## Path from question to supplement
1. **Planner queries.** These are frozen from the native run (`PLANNER_FREEZE.json`, sha `5538179d…`). There are usually three per question.
2. **Dense retrieval.** Jina 1024-d via KVault, top-k 16, unchanged.
3. **Lexical sidecar** (`repro/stage8f/native_multiarm_runner.py:690` calls `s8d.search_sidecar(fts, store, query, limit=16)`):
   - `fts5_or_query` turns every `scientific_query_tokens` phrase into a quoted OR term. Stop-words are included ("the", "of", "for").
   - SQLite FTS5 `bm25()` uses k1 = 1.2 and b = 0.75, hard-coded. The index has 88,881 nodes over the unicode61 tokenizer.
   - **16 rows per query.**
4. **Query fusion.** `aggregate_query_rankings` applies RRF (k = 60) across the per-query lists. It uses rank only; raw scores are discarded.
5. **Dense-preserving union.** All dense nodes, then lexical nodes, capped at 128 candidates.
6. **Bounded selection** (`bounded_dense_preserving_union`):
   - Candidates are re-sorted by lexical token overlap with the question and queries: count, then ratio.
   - They are then greedily packed within 20,000 B and 16 spans.
7. **Raw table snippets (D_P).** These come from dense documents' pages ±2 only, and require an anchor token.
8. **Packing, Stage 9 contract and C2** (≤2 spans, ≤10,000 B). The request is capped at 256,000 B.

## Where recall is lost
- **Step 3 is the only stage that can admit a node absent from dense.** A node outside the 16 rows of every query can never reach steps 5–8.
- **Step 6 favours long nodes once they are in the pool.** Overlap count grows with length. A table node that reaches the union is usually selected; q222 shows exactly this at depth 64.
- **The asymmetry.** Step 3 penalises length (b = 0.75), while step 6 rewards it. A long answer-bearing node therefore fails at the gate it cannot bypass.

## Length statistics (measured, `LEXICAL_AUDIT.json`)
| Measure | Tokens |
|---|---|
| Node median | 13 |
| Node mean (avgdl) | 31.1 |
| p99 | 660 |
| Sentence-kind mean | 16.4 |
| Paragraph-kind mean | 305.1 |
| Judged answer-node median | **84** |

Answer-bearing nodes are typically 2.7× avgdl, so they pay the b = 0.75 length penalty. For q222's table node (121 tokens), the BM25 denominator factor is 3.17 versus 1.0 for an average node. Short sentences matching "reported", "times" and "than" outrank it on every query.

## FTS5 re-implementation validity
| Check | Result |
|---|---|
| Mean top-96 set overlap with SQLite | 0.9965 (147 planner queries, 49 judged questions) |
| Minimum top-96 set overlap | 0.9375 |
| Top-16 order identical | 119/147 |

The remaining differences are tie order or tokenizer edge cases. The q222 target rank was reproduced exactly (35 = 35). Variant comparisons in `LEXICAL_RANKING_ABLATION.csv` are therefore like-for-like.

## Levers that keep the final context fixed
- **R, depth:** pass `limit` = 32/64/96 at step 3. The union cap (128), selection budget (20,000 B / 16 spans) and C2 are unchanged.
- **L, scoring function:** replace step 3's scorer (BM25L or BM25+ at published defaults) and keep depth 16.
- **Unchanged under both:** canonical Kohaku retrieval, dense, the planner, the answer model, Stage 9, C2, Score.py and candidate.json. Both are installed as experiment-scoped rebinds after a pinned-hash check (`retrieval_ablation.install`, `lexical_e2e.install`).
