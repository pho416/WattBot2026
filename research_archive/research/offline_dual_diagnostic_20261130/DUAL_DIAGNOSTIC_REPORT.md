# Offline dual diagnostic — contrastive S2 mechanism audit and 59-question loss decomposition

Zero paid calls and zero Qwen inference. Committed spend unchanged at **USD 0.431103080** (q057 once). All prior directories were read-only. No zero-touch question or Stage 19 data was accessed. Only the 59 exposed baseline questions and the 25 screened questions were used. Everything is saved in this directory: `WP1_CONTRAST_FORENSICS.json`, `WP2_GOLD_FREE_FEATURES_25Q.{json,csv}`, `WP3_BASELINE_59_LOSS_DECOMPOSITION.{json,csv}`, `HEADROOM_DECISION_MATRIX.json`.

**Reconciliation (asserted in `wp3.py`):** Frozen CP + Exact Adaptive E5 = **0.942897** (3.3690 lost question-points). The prefix intact-candidate oracle is **0.957869**. Selection Gap 0.8833 points (1.497 pp). Residual Oracle Gap 2.4857 points (4.213 pp). Distance to 0.960 = **1.0090 points (1.710 pp)**. The per-question rows sum exactly.

## WP1 — Contrast forensics (A = original CP, C = original score-aware C; positions 1-based, offsets in proxy tokens)

| Q | Block | A pos / offset | C pos / offset | Qwen | Notes |
|---|---|---|---|---:|---|
| **q029 gain** | Li table (EWIF 3.142), 4,873 tok | 99 / 31,618 | 16 / 2,544 | +.28 | promoted |
| | Li scope-2 definition paragraph (contains 3.1 L/kWh) | 61 / 22,515 | 12 / 1,448 | +.43 | promoted |
| | AWS WUE 0.18 (short / page) | 3 / 822; 4 / 894 | 3 / 1,066; 2 / 21 | +.80 | already near top |
| | Competing Talukder 1.8 (hydro-excluded) | 30 / 13,140; 92 / 30,746 | 53 / 23,247; 93 / 35,619 | −.62 / −.28 | **demoted** |
| | Competing Han U.S. WUE 0.14 | 53 / 20,441 | 9 / 1,348 | +.56 | promoted, unused by C |
| **q009 gain** | Jegham GPT-3 1,287 MWh | 32 / 10,258 | 3 / 106 | +.81 | promoted |
| | Jegham households 377,685 MWh / 35,000 | 29 / 8,899 | 39 / 11,286 | −.30 | not promoted |
| | Competing WPF single-family range | 43 / 13,182 | 49 / 14,794 | −1.26 | slightly demoted |
| | Competing Shehabi 6.7M households | 26 / 8,698 | 36 / 11,085 | −.34 | demoted |
| **q252 loss** | **Direct** gao "lifetime of a GPU is 4 years" | 23 / 4,999 | **3 / 265** | +.35 | **promoted** |
| | Direct gao page parent (contains "after 4 years…") | 15 / 3,240 | 4 / 293 | +.33 | promoted |
| | **Competing** Shehabi server lifetime 4.4 → 5 → 5.7 years | 9 / 1,585; 6 / 1,222 | **1 / 0; 2 / 69** | **+.76 / +.48** | promoted **above** the direct sentence |
| | Competing Luccioni "GPUs can theoretically last about five years" | 27 / 6,241 | 8 / 691 | +.00 | promoted |
| **q025 loss** | Luccioni direct "30% of all PPAs" | 1 / 0 | 1 / 0 | +2.14 | unchanged |
| | Competing Wu "30% of cumulative capacity" | 15 / 4,215 | **2 / 48** | +1.43 | promoted ahead of Luccioni's parent (3) |

**q252 deep dive:**
- (a) Burial of the direct evidence is **not** supported. The direct "4 years" sentence moves from position 23 (offset 4,999) to position 3 (offset 265), and its page block moves to position 4.
- (b) **Promotion and crowding of competing-scope lifetime figures is supported.** The two Shehabi server-lifetime blocks are placed at C positions 1 and 2, ahead of the direct sentence. The Luccioni theoretical-lifetime block is promoted to position 8. The distinct sources in the top 10 rise from 3 (A) to 7 (C).
- (c) Qualifier separation is not specifically evidenced. The direct sentence carries no "2024 average" qualifier in either arm.
- (d) The abstention is **not new** to A: the frozen A pool already has 2 of 5 `is_blank` samples. C turns that into 3 of 3.
- The model's explanations explicitly cite the 5.7-year server assumption and the ~5-year theoretical lifetime.
- **Verdict:** crowding (b) is the observable structural shift, and the decision to abstain is the model's. That is consistent with, but does not prove, a causal link.

**Cross-case synthesis:**
- q025 and q252 look like two severity tiers of one **competing-measurement promotion** pattern. In both, a high-Qwen competitor is promoted into the top positions beside or above the direct block. In q025 the competitor shares the numeric value (30), so only citations suffer. In q252 the competing figures differ (5.7 and ~5 versus 4), and the abstention follows.
- That "same value vs different value" distinction is my interpretation. It rests on two cases.
- In q029 and q009, C does the opposite for the competitor: the answer-relevant blocks are promoted while the competing blocks are demoted (Talukder to positions 53 and 93; WPF and Shehabi lower). Competing Han and Wu-type blocks are promoted in both families, but only some of them change the answer.

## WP2 — Gold-free selective activation (25 valid screening questions; descriptive only)

**2.1 Post-generation A-uncertainty (5-sample frozen A pool):**
- **q029** is a confident wrong consensus: `10` in 5 of 5 samples. An A-uncertainty gate would **not** fire.
- **q009** is wrong and fragmented: [117,129] ×2, 123 ×2, 123.5. No 3-vote ever forms, so the E5 fallback triggers and a low-consensus gate would fire.
- **q252** is 3/5 for `4` with 2 `is_blank` samples. q025 is 5/5 (correct answer, citation variation).
- **q052** is a scorer-wrong 3/5 majority (2.907) and also not flagged by a consensus gate.
- q061 and q112 are 5/5 genuine NA.

**2.2 Structural features (full table in the CSV).** Group values, with the ranges for the other 18 questions:

| | promoted frac | max upward jump | top-10 distinct-source Δ | Qwen top1−top5 gap |
|---|---|---|---|---|
| gains q029 / q009 | .300 / .195 | 83 / 61 | +1 / +1 | .42 / .34 |
| losses q252 / q025 | .108 / .059 | 60 / 13 | **+4** / +1 | .65 / 2.14 |
| guards q004 / q061 / q112 | .169 / .114 / 0 | 44 / 68 / 0 | −1 / −1 / 0 | 1.34 / .80 / .15 |
| other 18 | .019 – .457 | 9 – 91 | −2 to +3 | .18 – 1.58 |

**Findings:**
- No single signal separates gains from losses and stable successes. Promotion depth is larger for several stable successes (q086 .46, q193 .46, q190 .39, q097 .34) than for either gain.
- The only visible outlier is q252's top-10 source crowding (+4), but q138 (+3, stable) and q190 and q176 (+2) overlap it.
- Anchor displacement (A top-1/3/5 pushed down) and interleaving changes overlap heavily across groups.
- Four post-selected questions cannot validate a gate. I fit no boundary and tuned no threshold.
- **No structural signal looks plausible enough to justify local Qwen scoring of the remaining 32 non-screening questions.**

## WP3 — Where the 3.369 lost points sit

**Selection Gap (0.8833 points; E5 < oracle; 4 questions):**

| Bucket | Questions | Points | pp of 59 |
|---|---|---:|---:|
| `minority_correct_vs_wrong_consensus` | q052 (pool 2.907, 2.907, **2.9**, 2.907, **2.9**; E5 stops at k=4 on 2.907; official .25 vs 1.0) | .750 | 1.271 |
| `citation_only_split` | q025 (.067), q156 (.033), q190 (.033) | .133 | .226 |

**Residual Oracle Gap (2.4857 points; oracle < 1; 10 questions):**

| Dominant mode | Questions | Points | pp |
|---|---|---:|---:|
| `scope_or_definition_mismatch` | q009 (gold ref patterson2021 absent from CP; competing household benchmarks) | .950 | 1.610 |
| `evidence_utilization_placement` | q029 (Li and AWS operands present; all 5 A samples use Talukder 1.8) | .850 | 1.441 |
| `citation_attribution_only` | q086 .200, q138 .133, q150 .086, q156 .067, q171 .067, q190 .067, q252 .067 (answers correct) | .686 | 1.162 |

- The two answer-level questions (q009, q029) hold 72% of the residual. The seven citation-only questions hold 28%.
- Within the citation-only group, over-citation of extra documents accounts for q150, q171 and q252, plus q025 on the selection side. Gold documents are present in CP but not cited for q086 and q156. A gold co-reference is absent from CP for q190 and q138, which caps recall.
- Each question's observed evidence, interpretation, candidate pool, S1/S2 C outcome and answer/citation breakdown are in the JSON.

## WP4 — Headroom and decision

- **Selective C ceiling:** applying C only to q029 and q009 gives mean C official 1.00 and 0.61 (best-of-3 0.90) against E5 .15 and .05. That is **+1.41 points (+2.39 pp)**, which is 140% of the 1.009-point gap.
  - It would clear 0.960 *alone*, but only with a perfect gate on two post-selected, gold-assisted cases. q009 replicated at only 2 of 3.
  - The misfire cost is large: C on q252 costs −0.883 points.
  - A naive always-C comparison over the 25 screened questions nets about −0.16 points. This is not an exact comparison, because E5 pools 3–5 samples and C is a single or 3-sample mean.
- **Largest non-reordering buckets:**
  - **Citation attribution** is 0.819 points (1.39 pp) across 10 questions. Only 0.1 point of it (q025, q190) is recoverable from existing saved candidates, per the existing answer-conditioned citation audit (0.0017 mean). The rest needs a new attribution mechanism, and for q190, q138 and q009 it depends on gold co-references that are not in CP. Over-citation alone is 0.286 points (0.48 pp).
  - **q052 selection** is 0.75 points (1.27 pp). It is gold-assisted, because the only rule that picks 2.9 over 2.907 collapses two distinct measurement roles. Prior audits preserved that distinction, so the regression risk is high.
- **Remaining 32 questions:** do **not** spend local Qwen scoring on them. The structural audit gives no justification. Keep original C closed as a documented challenger.

**Recommended next workstream (not started):** an offline **A-versus-C disagreement adjudication study** using the saved S1/S2 observations. The question is whether any gold-free, source-grounded check, such as operand and scope agreement against the question or the existing operand-verification artifacts, separates the cases where the two unanimous streams disagree. The cases are q029 (C right), q009 (C mostly right) and q252 (A right). That is the only place where the replicated headroom exceeds the target gap, and it is the one unresolved piece the gate depends on.
