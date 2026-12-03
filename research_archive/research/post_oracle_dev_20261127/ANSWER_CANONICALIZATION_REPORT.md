# WP7 — General Answer Canonicalization Audit Report

**Date (UTC):** 2026-11-27  
**Decision:** **`HOLD`** (no new categorical rewrite rule implemented; Stage 18A D1 serializer preserved unchanged; `q052` precision ambiguity kept on **`HOLD`**).

---

## 1. Exact `Score.py` Categorical & Numeric Matching Behavior
Inspection of [`data/raw/Score.py`](file:///mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026/data/raw/Score.py#L91-L141):
- `canon_text(x)`: lowercases, replaces non-word punctuation with single spaces, collapses whitespace, and strips a single leading article (`the`, `a`, `an`). Internal words and conjunctions (`and`, `or`, `level`) are preserved verbatim.
- `strip_unit_echo(val, unit)`: strips tokens from `answer_unit` ONLY when `answer_unit` is non-blank; when `answer_unit == "is_blank"` (as in `q451`), `strip_unit_echo` is a no-op.
- Numeric tolerance: `±0.1%` relative tolerance with small absolute fallback.

## 2. Investigation of `q451` and Exposed Categorical Controls (`n=7` in Gate 3 60q)

| QID | Gold `answer_value` | `B5+RAFR` (`A0`) | Oracle (`O1` / `O2`) | `Score.py` Status |
|---|---|---|---|---|
| `q138` | `electricity generation` | `electricity generation` | — | Exact match (`val=True`) |
| `q190` | `CodeCarbon` | `CodeCarbon` | — | Exact match (`val=True`) |
| `q191` | `Edward J. Markey` | `Edward J. Markey` | — | Exact match (`val=True`) |
| `q293` | `real income effect` | `real income effect` | — | Exact match (`val=True`) |
| `q425` | `John Hennessy` | `John Hennessy` | — | Exact match (`val=True`) |
| `q176` | `transparency and accountability` | wrong span | `transparency and accountability` | Exact match once retrieved (`val=True`) |
| **`q451`** | **`node and system`** | wrong doc (`ebert2024`) | `node-level and system-level` (`O1`) / `node, system` (`O2`) | Rejected (`canon_text` yields `node level and system level` / `node system` ≠ `node and system`) |

## 3. Why No General Post-Processing Canonicalization Policy Is Implemented
1. **Risk of over-generalization on `q451`:** The source sentence in `tokenpowerbench2025:sec1:p1` literally reads *"captures GPU-, node-, and system-level power"*. Stripping `"-level"` suffixes or rewriting `"A, B"` → `"A and B"` globally would be brittle on valid categorical answers where `"level"` is essential or where a comma separates clauses/lists rather than a two-item conjunction.
2. **D1 preserved untouched:** Stage 18A D1 (`deterministic_v2=True`) already yields a clean `+0.0250` formatting lift with zero regressions across all 60 exposed questions.
3. **`q052` kept on `HOLD`:** `luccioni2024` Table 2 reports exact `2.907 kWh` while prose rounds to `"approximately 2.9 kWh"` (`0.24%` delta > `Score.py` `0.1%` tolerance). No general, gold-independent precision rule justifies degrading exact table precision to rounded prose.
