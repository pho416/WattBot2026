# Stage 18E — S1 Lightweight Operand Verification Probe & Stage 18C Clarifications

## 1. S1 Probe Verdict: **HOLD (Do Not Integrate)**

Evaluated `wattbot/operand_verification.py::requirements()` + Stage 18D observational `answer_certificate.py` offline against historical Gate 3 traces and raw M1 checkpoints for `q029`, `q252`, `q086`, and `q150` (zero new verifiers, zero hard abstention gates, Answer Contract V2 disabled):

| QID | Audit Group | Gold / Pred (`cit_f1`) | `operand_verification.requirements()` Output | Probe Finding |
|---|---|---|---|---|
| **`q029`** | `answer_failure` | `[16.9,17.6]` / `10` (`0.50`) | Extracted bogus entity **`'Using'`** (first capitalized word), `'Amazon'`, `'AWS'`, `None`; missed `'U.S. electricity'` | Cannot reliably bind the off-site U.S. electricity operand; false-positive entity role `'Using'` would fail binding on valid proofs. |
| **`q252`** | `answer_failure` | `4` / `is_blank` (`0.00`) | `[{'entity': 'AI', 'years': ['2024'], 'metrics': [], 'numeric': False}]` | Misclassified a numeric scalar question (`answer_unit='years'`) as `numeric=False` with empty `metrics`; cannot rescue the false abstention. |
| **`q086`** | `partial_citation` | `0` / `0` (`0.00`) | `[]` (empty roles) | Boolean/categorical question: `verify_operand_bindings` immediately returns `not_applicable_categorical`; zero effect on citation recall. |
| **`q150`** | `partial_citation` | `[304,360]` / `[304,360]` (`0.67`) | `[{'entity': 'GPT-3', 'years': ['2025'], 'scenario': 'inference'}, {'entity': 'GPT-3', 'years': ['2025'], 'scenario': 'projected'}]` | **REGRESSION RISK:** Missed `'GPT-4o'` entirely and mis-attached `2025` + `inference`/`projected` to `'GPT-3'`. Enforcing it would falsely reject `q150`'s **already-correct** `[304,360]` answer. |

**Conclusion:** Existing `operand_verification.py` fails to parse 3 of 4 target questions accurately and introduces a verified false-rejection risk on `q150`. **Mark S1 = HOLD.**

---

## 2. Stage 18C Clarifications

1. **49q Group Recall Metrics:** Across the 61 Stage 13 questions, `49` have manual `answer_node_groups` totaling **`55` distinct operand groups** (`6` multi-group questions). In Stage 18C, `grpRec` is `groups_hit / 55`, while `(X/49)` is the count of questions with **all** groups covered:
   - Candidate pool (`B0`): `46/55 = 0.8364` (`40/49` full).
   - Post-Packer-V2 (`B0_PackerV2`): `39/55 = 0.7091` (`34/49` full).
   - Post-Packer-V2 (`T1_depth192_PackerV2` & `T1_depth192_R1B_PackerV2`): **`41/55 = 0.7455`** (`36/49` full, `+2` full judged questions).
2. **Combined `R1-C` Execution Scope:** `R1-C` (C2 PUE/WUE unit recovery) operates at the downstream C2 PDF-span recovery stage (`wattbot/stage10a_evidence_recovery.py`) *after* Packer V2. Thus the 77q Packer V2 gate directly exercised `T1_depth192 + R1-B` through Packer V2, while `R1-C` was validated independently on real C2 target spans (`patterson2021`, `amazon2023`, `gao2025`, and 3 cross-measure negative controls) and has not yet been wired into `submit_pipeline.py`'s live C2 PDF scanner.
3. **Dense Encoder Truncation Audit:** In `node_fts`, `4,526` `paragraph` nodes have mean `1,912` chars: **`919` exceed `4,000` chars**, **`30` exceed `8,000` chars**, and **`1` exceeds `16,000` chars** (`max = 39,840` chars, i.e. ~10k tokens > Jina-v3's 8,192-token limit). While `kohaku_live.py` never truncates text in the LLM prompt (`truncated=False`), dense embedding of multi-table paragraphs >8k tokens is subject to encoder tail truncation — reinforcing why lexical FTS5/BM25L + `R1-B` sentence stitching remain essential complements to dense retrieval.
