# Offline feasibility audit — source-grounded disagreement adjudication

**Verdict: DEPRIORITIZE.** Zero paid calls and zero Qwen inference; committed spend unchanged at **USD 0.431103080** (q057 once). Prior directories were read-only. No zero-touch question and no Stage 19. Nothing was dispatched, and no E5, parser or scorer changes were made. Artifacts: `WP1_DISAGREEMENT_INVENTORY.{json,csv}`, `WP2_EVIDENCE_SUFFICIENCY_PACKETS.json`, `WP3_CITATION_LOSS_10Q.{json,csv}` (the file name is kept, but see the correction in WP3), `WP4_PILOT_DESIGN_AND_BUDGET.json`.

## WP1 — Disagreement trigger rate and negative controls

**Within the saved Baseline A pools (59 questions, 5 samples each):**
- 44 are unanimous in answer and citations.
- 5 are citation-only disagreements: q025, q086, q134, q150, q190.
- 10 are answer-level disagreements, listed below.

| Q | answer pool | E5 | oracle | |
|---|---|---:|---:|---|
| q009 | [117,129]×2, 123×2, 123.5 | .050 | .050 | |
| q052 | 2.907×3, 2.9×2 | .250 | 1.0 | selection loss |
| q138 | electricity generation×4, electricity | .867 | .867 | |
| q156 | 1.45×3, 1.44×2 | .900 | .933 | |
| q252 | 4×3, `is_blank`×2 | .933 | .933 | |
| q137 | 14.1×2, 14×2, 14.0 | 1.0 | 1.0 | **negative control** |
| q176 | 3 distinct phrases | 1.0 | 1.0 | **negative control** |
| q183 | **2.907×3, 2.9×2** | 1.0 | 1.0 | **negative control** |
| q293 | real income effect×3, income effect×2 | 1.0 | 1.0 | **negative control** |
| q515 | (15,14.6)×4, [15,14.6] | 1.0 | 1.0 | **negative control** |

Five of the 10 triggered questions are already perfect. q183 has the **identical pool as q052 with the opposite gold**.

**A vs C (25 valid screened questions):**
- 15 questions agree.
- 5 differ at the answer level: q004, q009, q029, q137, q252.
- 5 differ in citations only: q025 (replicated in S2), plus q086, q138, q171 and q190 (single S1 sample, unreplicated).
- **Replicated and substantive:** q029, q009, q252 (abstention versus answer) and q025 (citations).
- **Generation, rounding or string noise:** q004 (40.1 once), q137 (14.1 vs 13.96), and q293. q293 is not flagged at the answer-set level because its A and C pools contain the same two strings.

## WP2 — Is the scope distinction present in a minimal packet?

I built the packets with a deterministic, domain-general rule:
- take the number-and-unit claims from each candidate's explanation;
- match them verbatim against that candidate's cited documents' blocks;
- use a content-word overlap fallback when the explanation has no numbers;
- cap at 3 blocks and 1,500 tokens per candidate.

Packets are 10–49× smaller than the full CP (for example q029 2,489 vs 36,793 proxy tokens; q252 538 vs 21,670; q052 851 vs 27,286). The verdicts below are my reading of the verbatim evidence, not an LLM result.

| Q | Verdict | What the blocks actually say |
|---|---|---|
| q029 | SUFFICIENT_FROM_CITED_BLOCKS | Talukder: "**Excluding hydroelectricity** … as high as 1.8 L/kWh". Li: national average "consumption … 3.1 L/kWh". The qualifier sits in the same sentence as the number. |
| q025 | SUFFICIENT_FROM_CITED_BLOCKS | Luccioni: "30% of **all PPAs purchased by corporations worldwide**" matches the question. Wu: 30% of the cumulative renewable **capacities** purchased. |
| q252 | SUFFICIENT_WITH_TOP_K_SUPPLEMENT | The direct block says "GPU … 4 years" (undated, "one industry expert"). Shehabi says "**servers**" with 2000–2023 assumptions (the noun is in the neighbouring block 6). Luccioni says GPUs "**theoretically** last about five years". |
| q052 | **AMBIGUOUS_IN_SOURCE_TEXT** | One block holds the prose range end "0.06-2.9 kWh" and the Table 2 mean "image generation 2.907". Same entity, metric and timeframe; the values differ only in precision. This is not a scope disagreement. |
| q009 | **AMBIGUOUS_IN_SOURCE_TEXT** | Several household benchmarks coexist (Jegham 35,000 residential households / 377,685 MWh; WPF single-family 10,000–11,000 kWh; Shehabi 6.7M households). The question fixes none, and gold ref patterson2021 is absent from CP. |

**q252 abstention handling.**
- All five abstaining candidates (A 2, C 3) emit **empty formal citations**.
- The number-claim rule retrieved the Shehabi server-lifetime blocks 9, 6 and 3 from the abstaining explanation. Unioned with the non-abstaining cluster's Gao citations, that yields a workable packet.
- The "2024" in the question is absent from the direct block, so a **valid abstention cannot be excluded**.

**Negative controls (q137, q138, q156, q176, q183, q293, q515):**
- Sufficient: q138, q293, q515.
- Ambiguous: q137 and q156 (rounding variants), q176 (several phrasings for a causal chain), and q183 (the mirror of q052).
- Flip risk is **high for q176 and q183**.

Overall for the 12 audited cases: 5 are SUFFICIENT_FROM_CITED_BLOCKS, 1 is SUFFICIENT_WITH_TOP_K_SUPPLEMENT, and 6 are AMBIGUOUS_IN_SOURCE_TEXT.

## WP3 — Citation-only loss (correction: **8 unique questions**, not 10)

q156 and q190 appear on both lists (each carries a selection and a residual component), so the 0.819 points belong to 8 questions: q086, q138, q150, q156, q171, q190, q252, q025.

| Bucket | Points | Where |
|---|---:|---|
| `extra_redundant_or_unsupported_citation` | .386 | q086 .10, q138 .067, q150 .086, q171 .067, q252 .067 |
| `missing_citation_present_in_cp` | .200 | q086 .10, q138 .033, q156 .067 |
| `missing_citation_absent_from_cp` | .100 | q190 .067, q138 .033 |
| `selection_voting_only` | .133 | q025 .067 (Wu over-citation), q156 .033, q190 .033 |
| `extra_competing_scope_citation` | 0 as a residual; it is the cause of q025's selection loss | |

Under Frozen CP, without touching retrieval or Packer:
- **Recoverable from saved candidates by selection: 0.133 points.** That is consistent with the earlier same-answer oracle of .1.
- Theoretical ceiling: 0.719 points, if every false positive and every missing-but-present citation were fixed. This would need a new attribution mechanism and a gold-free verifier that does not exist.
- Hard retrieval ceiling: 0.100 points, because the gold co-reference is absent.
- Of the false-positive points, 0.219 are on documents that do not contain the answer value (identifiable without gold). A further 0.167 (q086) cannot be tested, because its answer is the single digit 0.

## WP4 — Design (not executed) and decision

**General contract** (no question-specific terms, no gold tolerances):
- **Trigger:** activate only when the saved A answer pool or the selected A and C answers contain ≥2 distinct exact answers. Citation-only differences never trigger.
- **Packet:** the rule above, with the abstention special case.
- **Verification criteria:** target entity, metric definition, qualifier and timeframe, direct versus proxy grounding, and valid versus spurious abstention.
- **Fallback:** if no single candidate has verbatim support, keep the Baseline A / E5 selection unchanged.

**Trigger exposure.** The union is 12 questions (10 within-A and 5 A-vs-C, with overlap). Six are negative controls (q004, q137, q176, q183, q293, q515). The worst case if the adjudicator picks the worst saved candidate is **3.0 points** (q004, q176, q183, q293 at 0.75 each).

**Headroom versus the 1.009-point gap:**
- Verifiably resolvable gains are q029 (+0.85, which needs a C pool for every question and cannot be reached from within-A, where 5/5 are wrong) plus citation selection (+0.133). That totals **0.983, short by 0.026 points (0.044 pp)**.
- The remaining large gains are ambiguous: q052 (0.75) is mirrored by negative control q183, and q009 (0.95) has no fixed benchmark.

**Pilot cost if ever authorized** (not dispatched): 12 adjudicator calls (new paid LLM calls, though no new answer generation). Expected cost about **$0.004** (about $0.008 if replicated). The first call needs a cumulative cap ≥ $0.4729. The expected peak with the unchanged $0.0418 reservation is about $0.4766, so a cap of $0.48–0.50 would be needed. A worst case of every call at reservation would be about $0.933.

**Readiness: DEPRIORITIZE.**
- The one verifiably resolvable large case needs C everywhere.
- The largest within-A loss (q052) is a precision ambiguity with a mirrored control.
- Half the within-A triggers hit questions E5 already scores 1.0.
- Even perfect adjudication of the resolvable cases would fall short of 0.960.
