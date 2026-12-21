# Matched backbone and CP failure audit

Decision: **PRV + R_v2_tbl remains the provisional development backbone; CP remains an experimental challenger.** No new implementation or paid requests were made. All findings use the completed 60q comparison, its source-tagged saved request bodies, existing factorial responses and prior historical responses. The four accepted 77q proxy displacements remain exceptions, not evidence that baseline recovery is universally non-evicting. q004's historical regression is unwaived. The q057 interrupted request remains unresolved and its $0.008842312 reservation is untouched.

## What remains wrong

Backbone answer failures are q009, q029, q176 and q252; CP answer failures are q009, q029, q052 and q183. The official evaluator marks partial or zero citation F1 on 12 backbone and 11 CP questions. These are **reference-match failures**; a non-gold citation is not necessarily factually false. Source visibility checks below establish document ID presence, not that the necessary passage supports the answer.

| QID | Backbone → CP answer; citation F1 | Observed failure and trace |
|---|---|---|
| q009 | 123 → 123; 0 → 0 | Same request and shared response; gold range 116.9–121.7. Gold `patterson2021` is absent from both contexts; cited docs are neither gold reference. Retrieval/evidence gap is supported, but the precise cause of the wrong value is not isolated. |
| q025 | 30 → 30; 0.6667 → 0.6667 | Same response; correct gold doc plus extra `wu2021b`. |
| q029 | 10 → 10; 0.5 → 0.5 | Both gold documents are visible, but responses cite `talukder2026` instead of `li2025b` for the electricity operand. The combined arm changes evidence and placement; saved factorial outputs still return 10 in every cell. Visibility alone does not prove the right operand was usable. |
| q052 | 2.9 → 2.907; 1 → 1 | Answer regression against gold 2.9; both versions were already visible in the baseline. Precision and attribution are analyzed below. |
| q057 | 0 → 0; 0 → 0 | Identical request, reused historical response cites three non-gold docs; gold `tokenpowerbench2025` absent from context. Financial status of the interrupted pinned request remains uncertain. |
| q086 | 0 → 0; 0 → 0 | Same response; both gold doc IDs are visible but neither was cited. Evidence sufficiency at passage level is not established by document presence. |
| q138 | electricity generation → same; 0.3333 → 0.3333 | Same response cites one of three gold refs and two extras; `bolaoszuiga2026` is absent from context. |
| q150 | [304,360] → same; 0.5 → 0.5 | Both gold doc IDs visible; `patterson2021` is omitted and `hybridcluster2024` added. Requests differ by placement only, but this is a single response per changed body. |
| q156 | 1.45 → 1.45; 0.5 → 0.5 | Both gold doc IDs visible; `strubell2019` is omitted and `dodge2022` added. Requests differ by placement only. |
| q171 | 100000 → same; 0.6667 → 0.6667 | Correct gold `agl2025` plus extra `glc2025`; requests differ by placement only. |
| q176 | incorrect qualitative value → transparency and accountability; 0 → 1 | Child descent brings `ebert2024:sec6:p6:s245` with the referent and target sentence into the saved request. The document ID itself was already visible in the baseline; document-level presence did not ensure target-span propagation. |
| q183 | 2.907 → 2.9; 1 → 1 | Answer regression against gold 2.907, using the same source and competing numerical forms as q052. |
| q190 | CodeCarbon → same; 0.5 → 0.5 | Correct answer, but both responses cite `morrison2025` in place of gold `luccioni2024`, whose ID is absent; the other gold ref is cited. CP also adds child-descent snippets. |
| q252 | is_blank → 4; 0 → 0.6667 | GAO's four-year expert estimate was already in the baseline; CP adds a separate Morrison study's internal four-year GPU assumption. CP cites both, adding a non-gold reference. Agreement plausibly encourages an answer, but the assumption does not prove a 2024 population average. |

q004 is not a failure in either current matched response (both 40) but remains a **mandatory unresolved historical guard**: the frozen historical backbone produced 40.1 against gold 40.

## Reciprocal precision failures and attribution

Both q052 and q183 use `luccioni2024`; the source's prose says 2.9 kWh while Table 2 gives 2.907. q052's gold is 2.9 and q183's gold is 2.907. The official scorer applies 0.1% relative tolerance with an absolute 0.001 fallback, so the difference of 0.007 is rejected in both directions. This creates an evaluator/precision-convention conflict between two related questions; it is not evidence that one cited value is fabricated.

The baseline request already contained both forms for each question. In the saved backbone request, q052 contains one occurrence of 2.907 and four of standalone 2.9; q183 contains one and five, respectively. CP adds the same source-tagged child `luccioni2024:sec6:p7:s121`, a prose passage with 2.9, increasing the 2.9 count by one in each. CP additionally adds a `husom2024` child for q183. Full original baseline evidence survives in these 60q CP requests. This is a concrete **changed source evidence** and prominence difference, not merely a cue relocation.

For both questions, placement-only is exactly the baseline body: no evidence appears after the cue to move. Child descent changes the body, and CP places its newly recovered source-tagged blocks before the cue. No cached child-only answer with the relevant original-placement source SHA was found for either question, so there is no observed C-versus-CP answer contrast to isolate placement from child descent. The measured B-versus-CP differences combine changed evidence, placement of that evidence, and separate generations.

There is direct evidence of output instability or backend/routing differences for q052: an earlier Wafer-reported response to the same model-visible baseline body returned 2.907, while the later pinned Wafer baseline returned 2.9. Temperature was requested as zero, but historical endpoint/backend revision is not attested. This demonstrates that generation/routing variability is a live alternative explanation; it does not identify random sampling as the cause. q183's matched B and CP responses likewise are different generations with different evidence, so no causal allocation between added snippets, their placement, and variability is justified. Both explanations mention both numeric forms. Do not claim that adding the 2.9 passage caused either switch.

## Factorial evidence and policy

Existing q176 factorial responses show B=P=0.05, C=0.25, CP=1.00; C contains the target passage after the answer cue and CP moves it before the cue. This is consistent with a placement effect when the child is present, but C and CP are single generations from differing request bodies and historical reuse; variability is uncontrolled. For q252 B=P=0.05 and C=CP=0.90: source recovery and its associated generation changed the outcome, while observed placement difference was zero. q029 stays 0.1167 in every factorial cell. These observations do not identify a universal mechanism.

A selective CP policy is **not justified by this exposed sample**. Child descent activates on both wins and both precision losses. A numeric-question veto would also suppress q252's win; a nonnumeric-only rule could select q176 in this sample but is a post-hoc hypothesis, with no independent evidence of generalization. Choosing by question ID, gold value, observed success, or known outcome would leak evaluation labels. The 45q sensitivity excluding reused screening responses contains zero wins and two losses (−0.0333 mean score), but its selection is nonrandom and is not an untouched holdout. No safety or promotion conclusion follows from 60 exposed questions.

## Prioritized next experiments — proposals only

1. **Precision and reference audit, offline first.** Inspect source precision and question wording independently for q052, q183, q004 and other already-exposed numerical cases; document gold convention and tolerance conflicts without changing labels, canonicalization, or predictions. Predeclare exact-source and rounded-prose strata and successful controls. This tests whether a proposed task-level convention is even inferable without gold leakage.
2. **Isolated placement × child-descent variance study, conditional on separate budget authorization.** Before any calls, freeze an exposed-development cohort and full B/P/C/CP request bodies, source identities, q004 guard and matched successful text/visual controls. Include q052 and q183 diagnostically, but do not use their outcomes as policy rules. Collect independent repeated responses for identical bodies as well as the missing child-only arms, preserving provider, price, context and output contract. Compare answer and citation transitions, per-question factorial effects and within-body variance; do not conflate a single C→CP contrast with a causal placement effect.
3. **Reference-citation and propagation audit, offline.** Trace required passage-level evidence, not just document IDs, for q009, q057, q086, q138, q150, q156, q171 and q190. Separate missing sources/spans from extra citations and source selection; examine controls and actual selected sources before proposing any retrieval or citation experiment. Do not assume a gold-reference mismatch proves a factual error.
4. **Policy evidence only after a predeclared broad development screen.** If a non-question-specific rule is hypothesized, freeze its observable features and selection thresholds before outcome scoring; compare it with backbone and always-CP on the same exposed development cohort, including q004, precision, citation, textual and visual controls. Account for changed bodies, reused responses and regressions. A separate independent protocol would be needed before claiming generalization; no zero-touch material is exposed here.

S, B operand organization and numerical canonicalization remain on HOLD. No implementation, paid calls, promotion, zero-touch exposure or Stage 19.
