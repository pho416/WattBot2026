# Table / lexical retrieval validation (Stage 13A)

## Evaluation set
- **Manifest:** `EVAL_MANIFEST.json`, frozen before any configuration ran (sha256 `50aaed03…`). 61 questions with genuine frozen planner queries.
- **Roles:**
  - 1 diagnostic: q222.
  - 5 regression controls.
  - 50 independent in scope.
  - 5 independent but out of scope per the brief (q216, q220, q482, …). These are reported, not counted.
- **Judging:**
  - 49 questions have answer-node judgments (quote-shingle ≥0.8 or manual operand groups).
  - The other 12 use document recall only.
  - The gold answer was not used to choose any configuration.
- **Harness:** every configuration runs the **real BD_C2 build**. Only the lexical sidecar changes.
  - R0 reproduced all 17 frozen native BD_C2 request hashes, so the harness is exact.
  - Per-record data: `RETRIEVAL_DEPTH_ABLATION.csv`. Aggregates: `RETRIEVAL_SUMMARY.json`.

## Methods actually tested
| Family | Configuration | Tested at | Final context |
|---|---|---|---|
| R | depth 16 (R0, control) / 32 (R1) / 64 (R2) / 96 (R3) per query | lexical stage + end-to-end | unchanged budget: 20,000 B / 16 spans; max supplemental bytes 20,000 in all configs |
| L | FTS5 bm25 re-implementation (validated against SQLite) | lexical stage | — |
| L | BM25L, δ=0.5 (published default) | lexical stage + **end-to-end (L1)** | unchanged budget |
| L | BM25+, δ=0.5 (published default) | lexical stage | — |
| L | b=0.5 and b=0.25 | lexical stage, **sensitivity only** (never selected) | — |
| S | reranking | **not run**: ranking among admitted candidates was never the failure (see below) | — |
| Table index | separate table-row index | **not built**: the q222 table is already one FTS5 node; its failure is admission, not representation | — |

## Lexical stage (raw per-query top-D membership of a judged node; 49 judged questions)
| Variant | indep. recall@16 | @32 | @64 | @96 | indep. MRR (RRF-aggregated) |
|---|---|---|---|---|---|
| FTS5 bm25 (current) | 0.773 | 0.818 | 0.864 | 0.864 | 0.374 |
| BM25L default | **0.909** | 0.909 | 0.909 | 0.932 | **0.511** |
| BM25+ default | 0.886 | 0.909 | 0.909 | 0.932 | 0.501 |
| b=0.50 (sensitivity) | 0.864 | 0.886 | 0.886 | 0.932 | 0.432 |
| b=0.25 (sensitivity) | 0.886 | 0.909 | 0.909 | 0.955 | 0.425 |

- **BM25L gains at @16:** q222 (diagnostic), q241, q355, q393, q506, q528, and q220 (out of scope). It has **no @16 losses**.
- **Rank movement inside the top 16 is not neutral, though.** On q469 the decisive short sentence falls from aggregated rank 3 to 34.

## End-to-end (what the answer model would actually receive)
| Config | Diagnostic q222 | Independent in scope (39 judged / 50) | Requests changed | Supplements added vs R0 (judged / same gold doc / off-gold doc) | Regressions |
|---|---|---|---|---|---|
| R0 (16) | missing | judged text in 37/39; all groups 37/39 | — | — | — |
| R1 (32) | missing | 37/39; 37/39 | 42/50 | 156 (2 / 46 / 108) | none |
| R2 (64) | **recovered** | 37/39; 37/39 | 46/50 | 185 (2 / 49 / 134) | none |
| R3 (96) | recovered | 37/39; 37/39 | 48/50 | 189 (0 / 55 / 134) | none |
| L1 (BM25L @16) | **recovered** | 37/39; **36/39** | **50/50** | 265 (1 / 70 / 194) | **q469 loses its second operand group** (wattgpu2026 s22) |

- **Controls:** no losses under any configuration. All requests changed.
- **Out of scope:** no gains, no losses.
- **Bytes:**
  - q222 request: 138,411 B at R0, 138,357 at R2, 138,420 at L1.
  - The supplemental budget never exceeded 20,000 B.
  - Medians are unchanged within ±0.1%.

### Why the lexical-stage gains do not become end-to-end gains
- Each BM25L lexical-stage gain (q241, q355, q393, q506, q528) **already had its judged text in the R0 request**, through native Kohaku context or dense-page neighbours.
- In scope, only q016 and q516 lack judged evidence at R0. Neither is reachable lexically: best rank 71–498 under every variant.
- So in this manifest the measurable end-to-end headroom for lexical recall outside q222 is essentially zero.

### Distractor load
At R2, 134 of 185 new supplements (72%) come from documents that are not gold for the question. They displace other supplements within the fixed budget. That is a cost with no measured independent benefit.

## Conclusions by evidence level
| Claim | Level |
|---|---|
| q222 fails because b=0.75 length normalisation keeps a 121-token table node at ranks 35/38/71 | reproduced (exact SQLite ranks + validated re-implementation) |
| Depth 64 or BM25L recovers q222 without growing the context | diagnostic-case improvement |
| BM25L improves lexical-stage recall on independent questions | independent validation **at the lexical stage only** |
| Any end-to-end improvement on independent questions | **not observed** (R2: 0 gains; L1: 0 gains, 1 regression) |
| Native answer improvement | not measured |

**Decision: BD_C2_R is not proposed for integration.**
- Depth 64 is q222-specific churn.
- BM25L regresses q469 by displacing short sentence evidence, the mirror image of the q222 problem.
- A per-node-kind length policy (paragraph vs sentence) is a plausible research hypothesis. It would be a new mechanism designed after seeing q469, so it needs a fresh independent set before any claim.

---
## Addendum (final focused run): L2 and F1
**Pre-declared configurations:** published defaults, nothing tuned.
- **L2:** BM25L, per-query depth 64.
- **F1:** per query, the SQLite FTS5 bm25 top-96 and the BM25L top-96 are fused with RRF (k = 60, the pipeline's existing constant), then the pinned top-16 is kept.

Both ran on the verified extraction cache. Every F1 rebuild in 13C was hash-equal to its F1 run.

| Config | q222 (diagnostic) | q469 (both operand groups) | Independent in scope: judged / all groups (of 39) | Gains | Losses | Requests changed (of 50) | Supplements added (judged / gold doc / off-gold) | Median build (warm) |
|---|---|---|---|---|---|---|---|---|
| R0 control | missing | 2/2 | 37 / 37 | — | — | — | — | — |
| R2 depth 64 | recovered | 2/2 | 37 / 37 | none | none | 46 | 185 (2 / 49 / 134) | 6.9 s |
| L1 BM25L@16 | recovered | **1/2** | 37 / 36 | none | **q469** | 50 | 265 (1 / 70 / 194) | (uncached) |
| L2 BM25L@64 | recovered | **1/2** | 37 / 36 | none | **q469** | 50 | 248 (2 / 63 / 183) | 5.6 s |
| **F1 fusion** | **recovered** | **2/2** | **38 / 38** | **q516** | **none** | **42** | **129 (1 / 38 / 90)** | **3.7 s** |

- **Controls:** no losses under any configuration.
- **Out of scope:** no gains, no losses.
- **Supplemental budget:** never above 20,000 B.

**How F1 gains q516.**
- The gold paragraph `greenserv2026:sec8:p9`, which contains the judged sentence s359, appears in neither single ranker's top-16.
- It ranks moderately in both lists, so RRF lifts it into the top-16. That is the textbook fusion effect, not a question-specific rule.

**Why F1 keeps q469.** The FTS5 list still ranks the short "43%" sentence highly, so fusion does not lose it the way pure BM25L does.

**Decision: F1 is the single retrieval challenger (BD_C2_F).**

| Claim | Evidence level |
|---|---|
| q222 recovered | diagnostic-case improvement |
| q516 gained | independent validation, but **one question out of 39**, with modest headroom |
| No regressions on the 50 independent, 5 control and 5 out-of-scope questions | independent validation |
| Native improvement | **not measured** |

F1 still changes 42/50 requests and adds 90 off-gold supplements, so native evaluation is required before integration.
