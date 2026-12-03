# S3 structural weaknesses: cached-only analysis (2026-12-04, USD 0)

Script `structural.py` (writes `POLICIES.json`), plus the eval-side stance × correctness table below.

## 1. Candidate-conditioned summary consistency (all saved S3 records: 68 summaries)
**Stance of each summary toward its own candidate** (S3 validity verdict):
- 46 support it.
- **22 refute it.** 13 of these say so explicitly ("does not support", "points the other way").

So candidate-conditioned summarisation does not reliably write *for* its candidate. The S3 prompt's rule 5 tells it to say when the evidence does not support the prediction, and it does.

**Ranking uses the candidate labels, with evidence pooled from both passages.** RANK_QC shows "Passage n (candidate: X)". The ranker picks the candidate it believes answers the question, using evidence from either passage.
- In 9 order-consistent decisions, both summaries refuted their own candidates. The winner was then supported by the *loser's* summary, e.g. q557: the Raspberry Pi summary computes that Jetson uses less energy.
- Provenance is preserved as labels, but each candidate's support is not judged from its own summary alone.

**Pairwise correctness by own-summary stance** (pairs with exactly one correct candidate; boolean pairs removed because the normalisation fix merges them):
| Stance (winner / loser) | Ranking correct |
|---|---|
| supports / refutes | **6/6** |
| supports / supports | 7/10 (errors q138, q507, q103: conventions / term choice) |
| refutes / refutes | **2/5** (q243, q011 right; q557, q045, q293 wrong) |
| inconclusive (tie → historical) | 5 cases |

**Exact candidate span:**
- in a verbatim-verified quote of its own summary: 26/68;
- mentioned only outside quotes: 39;
- absent: 3 (all normalised forms, e.g. "1" vs "True").

The q138 pattern, a correct candidate whose phrase is in the context (5×) but never quoted, is common: the summary paraphrases instead.

**Quotes:** 156/186 verbatim. Most misses are punctuation or hyphenation. S3 has no programmatic quote check.

## 2. q557: what the question asks vs what the paper measures
- **Question:** "In a benchmark of small edge devices running on-device AI inference, which device consumed the least energy: the general-purpose single-board computer, or one of the specialized AI accelerators?" Gold: Raspberry Pi.
- **What sobhani2025 measures:** "F1 score, inference time, inference power, and memory usage". It reports power (W), never energy (J).
- **Author claim:** "Raspberry Pi is energy-efficient but lags in speed and memory handling". This is the overall summary across ML, DL and LLM experiments, i.e. a power-based efficiency statement.
- **Fig. 6 (LLMs only)** gives power and time for 5 configurations (RPi, RPi+INCS, RPi+GCU, NJn LiteRT, NJn TensorRT):

| Workload | RPi power | Lowest power | RPi energy (P×t) | NJn TensorRT energy (P×t) |
|---|---|---|---|---|
| TinyBERT | 46.5 W × 9.86 s | RPi (46.5 W) | 458 J | 52.05 × 4.08 = 212 J |
| phi-2-orange | 62.4 W × 32.76 s | RPi+INCS (43.2 W) | 2044 J | 75.52 × 6.0 = 453 J |

- **The two do not contradict each other; they differ in scope and definition:**
  - the author's claim is about average power across all model families;
  - the derived quantity is energy per LLM inference on two models.
- The question says "energy", but the source supports only the power-based claim. The benchmark item encodes the author's claim.
- S3's summary rule 4 (derive operands) turned this into an energy computation the paper never makes. The result is scientifically coherent for the figure, but it answers a different quantity and scope.

## 3. Validity × ranking interaction
- Native SuRe scoring always selects. When both candidates fail validity, it falls back to ranking alone. That is the refutes/refutes row above: 2/5 correct, decided by cross-summary evidence.
- Replacing a production answer under those conditions has no support from the mechanism's own signals.

**Fallback policies** (exploratory; validation failures were already inspected; no thresholds; replay on corrected pools):
| Policy | Design (hist 13/20) | Validation (hist 20/20) |
|---|---|---|
| P0 native S3 | 15/20: +q011 +q291 +q441, −q293 | 17/20: −q138 −q507 −q557 |
| P1 keep historical if no candidate passes validity | 15/20: +q291 +q441 | 18/20: −q138 −q507 |
| P2 replace only if the challenger passes validity | 15/20: +q291 +q441 | 18/20: −q138 −q507 |
| P3 replace only if hist-vs-challenger ranking is order-consistent | 14/20: +q291 +q441, −q293 | 17/20: −q138 −q507 −q557 |
| P2+P3 | 15/20: +q291 +q441 | 18/20: −q138 −q507 |

P1/P2 prevent q557 and q293 (both refutes/refutes) and give up q011, which was also a refutes/refutes win. Net across both sets: P0 +3/−4; **P2 +2/−2**.

## 4. Replay verification
- After production normalisation: 22 records replay exactly (pool unchanged); 8 collapse to one candidate (= historical); **0 approximate**.
- Candidate IDs, summary assignment and cached pairwise decisions are therefore unchanged wherever a decision is still made.
- **Regression reconciliation:**
  - Before the fix, 12 regressions: validation 10 (7 boolean + q138, q507, q557) and design 2 (q151 boolean, q293).
  - The fix removed the 8 boolean regressions (7 validation + q151).
  - My earlier message said "8 of 11"; the correct total before the fix is 12.
  - After the fix, 4 regressions: q293, q138, q507, q557.
  - Under P2, 2 regressions: q138 and q507.

## 5. Attribution of the remaining weaknesses
| Cause | Cases | Addressable without new calls or tuning? |
|---|---|---|
| Forced selection when no candidate is valid | q557, q293 (and the lucky q011) | yes: P1/P2, a principled gold-free rule (exploratory) |
| Candidate-summary inconsistency (self-refuting summaries, cross-summary wins) | 22/68 summaries; 9 cross-summary decisions | no: it is in the S3 summary/ranking design |
| Scientific measurement interpretation (claim vs derived quantity) | q557 | no: needs question-intent modelling |
| Benchmark conventions (span length, spelling) | q138, q507 | no: unavoidable for a gold-free selector |

**Decision:** S3 is not deployed; E5 and 0.904 are preserved.
- With P2, the frozen S3 is net neutral on everything inspected (+2/−2).
- The validation set cannot show gains, because none of its questions is a historical error.
- The remaining losses are conventions that no gold-free selector can avoid.
