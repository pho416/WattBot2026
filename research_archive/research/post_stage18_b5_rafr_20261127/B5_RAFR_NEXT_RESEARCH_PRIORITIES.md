# `B5+RAFR` Bottleneck Diagnosis & Next Research Priorities (WP4)

**Date (UTC):** 2026-11-27  
**Scope:** Mapping the 10 verified `B5+RAFR` answer failures and 6 partial citations to candidate improvement directions, without duplicating existing components (`F1` BM25/BM25L, `T1_depth192`, `Packer V2`, `C2`, `WP3 protected expansion`, `RAFR-v1 + VL-Reranker + A1-E0`, observational `ECLL`) and without implementing new variants during this stage.

---

## 1. Intervention-to-Failure Mapping Matrix

| Candidate Direction | Target Failures (Answer / Citation) | Max 60q Score Headroom | Existing Overlap / Prior Result | Priority Verdict |
|---|---|---:|---|---|
| **1. Improved planner decomposition** | `q156`, `q451` (ans) | `+0.0306` | `P1` held in 18B.1 due to direct-answer leakage on `q138`/`q057`; needs strict query-only prompt guard (no answer leakage) | **HIGH (Priority 1)** — fixes verbatim-query fallback on multi-hop/technical questions |
| **2. Selective targeted evidence recovery** | `q009`, `q176`, `q189`, `q221` (ans); `q057`, `q138`, `q190` (cit) | `+0.0567` (ans) + `+0.0110` (cit) | `C2` (`repro/stage18c/c2_unit_recovery.py`) only recovers unit-bearing lines; misses non-unit qualitative spans (`q176`), table headers (`q189`), and second-doc table rows (`q221`). Do NOT duplicate `C2` unit regexes — target table-header binding & missing-entity second-doc recovery | **HIGH (Priority 1)** — largest verified answer headroom (`4/10` failures) |
| **3. Semantic operand & scope binding** | `q029`, `q009`, `q252` (ans) | `+0.0305` | Observational `ECLL` M4/M5 (`stage18d`) already logs operand/scope certificates without mutating context; oracle `O2`/`O3` will measure whether distractor pruning or explicit operand-scope binding fixes `q029` & `q252` | **MEDIUM-HIGH (Priority 2)** — test via `O2`/`O3` oracle before building |
| **4. Visual comparative extraction** | `q410` (ans) | `+0.0158` | `A1-E0` (`Qwen3.5-9B`) extracted single-bar `2007` (`70M+8M`) without cross-year extrema; `V1-Prompt` was held only while `/tmp` VLM weights were absent (now restored!) | **MEDIUM (Priority 3)** — clean, isolated visual prompt/extraction upgrade for extrema/trend charts |
| **5. Citation selection (primary-source & dedup)** | `q025`, `q086`, `q150` (cit) | `+0.0072` | `q025` (`-0.10`), `q150` (`-0.1333`), `q086` (`-0.20`) all have correct answers with gold refs already visible | **LOW-MEDIUM (Priority 4)** — small ceiling (`<= +0.0072`), watch out for regressions |
| **6. Field-aware lexical retrieval** | `q189`, `q221` (table headers/rows) | overlaps #2 | `F1` (`BM25 + BM25L` at `depth=192`) already strong on prose; table-header preservation is better solved via table-unit metadata/targeted recovery than another global lexical branch | **DEFER** — avoid duplicating `F1` |
| **7. Learned sparse retrieval (SPLADE/BGE-M3)** | `q176`, `q451` | overlaps #1/#2 | Heavy index/training cost; `q451` is a planner fallback issue first, and `q176` is a section-ranking issue | **DEFER / LOW** — wait for oracle `O1`/`O2` results |
| **8. Late-interaction retrieval (ColBERT)** | `q176`, `q189`, `q221` | overlaps #2 | High storage/latency overhead; offline evidence shows `Packer V2` + `depth=192` already hits `0.9767` doc recall on 77q | **DEFER / LOW** — not justified unless `O1`/`O2` shows broad lexical ceiling |
| **9. Source-grounded numerical reasoning** | `q009`, `q029`, `q156`, `q221` | `0.0000` standalone | M1 did exact arithmetic in every case (`1.29e6/10448=123`, `1.8/0.18=10`, `1.67/1.10=1.52`); errors were **input operand selection/retrieval**, NOT arithmetic! | **HOLD** — arithmetic is not the bottleneck |
| **10. Alternative answer-generation models** | `q252`, `q029` (if `O2`/`O3` fail) | contingent on WP6 | Only justified if `O2`/`O3` oracle shows M1 still fails `>= 50%` of text-verifiable failures even with minimal verified evidence | **CONTINGENT ON WP6 ORACLE** |

---

## 2. Non-Actionable / Do-Not-Hack Item
- **`q052` (`2.907` vs `2.9`, `Score.py` `0.1%` tolerance):** Exact Table 2 value in `luccioni2024` vs rounded prose value. Do **not** add rounding heuristics or question-specific rules.

---

## 3. Recommended Execution Sequence (Pending Authorization)
1. **First (Diagnostic, `\$0.05` cap, 20 unique M1 requests):** Authorize and run the WP6 oracle experiment (`B5_RAFR_DIAGNOSTIC_BUDGET.json`) to empirically separate retrieval bottlenecks (`O1`) from context-distraction / operand-binding / abstention ceilings (`O2`, `O3`).
2. **Second (Targeted Engineering, informed by oracle):**
   - If `O1`/`O2` confirms retrieval bottleneck (`>= 3/5` flipped): implement guarded planner decomposition (fixing `P1` leakage) + table-header/second-doc selective recovery.
   - If `O2`/`O3` confirms binding/abstention bottleneck on `q029`/`q252`: focus on operand-scope binding and temporal-qualifier calibration.
   - Independently, test comparative extrema visual extraction on `q410` using the restored `/tmp` `Qwen3.5-9B` runtime (`\$0.00` local GPU).
