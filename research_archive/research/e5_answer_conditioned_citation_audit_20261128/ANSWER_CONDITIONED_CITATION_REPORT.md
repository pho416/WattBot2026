# Answer-conditioned citation and numerical-intent audit

**Scope:** 295 saved responses for 59 exposed questions, q057 excluded. The frozen Exact Adaptive E5 score is **0.942897498**, using original Score.py document citation F1. No paid calls, selector, P3 change, backbone change, or Stage 19 access.

## Citation variability and oracle limits

- All 295 saved responses were inventoried. Exact selected `answer_value` matched in **275/295** full samples and **175/189** samples observed by adaptive E5 before its stop. The other answers were excluded from citation comparisons, not from the inventory.
- Multiple citation sets occur on **5/59** questions with all five samples, but **4/59** within the adaptive windows. q134’s diversity is exclusively after stopping.
- An oracle choosing the highest-gold-F1 citation set among responses with the same answer and answerability can improve **2/59** questions, q025 and q190. Aggregate official-score headroom is **0.100000 points / 59 = 0.001694915 mean**, both within existing adaptive windows; the resulting oracle mean is **0.944592413**. This is an upper bound on this saved same-answer candidate set, not evidence of a deployable selector or a scientifically superior citation set.
- Both improving samples have provider response IDs. Restricting alternative candidates to ID-bearing responses leaves this headroom unchanged, while 38/295 historical reuse records overall lack IDs and repeated sampling is not guaranteed independent.
- Every cited source ID in the 275 same-answer samples was visible in its frozen context. Across 77 question/source entries and 35 source assets, each asset hash matched the existing parse manifest and at least one 100-character normalized context window matched that PDF. A matched window may be unrelated to the claim; it is not entailment. Targeted claim-span checks and prior passage review are reported separately below.

## Priority questions

“Best” means empirical scorer F1 among saved samples sharing the selected answer; it does not imply source quality. Indices are one-based.

| Q | E5 refs / F1 | Same-answer samples: full / adaptive | Best F1 full / adaptive | Source-grounded assessment |
|---|---|---:|---:|---|
| q025 | luccioni2025a, wu2021b / 0.667 | 5 / 3 (k=3) | 1.000 / 1.000 | Luccioni directly states the corporate PPA share; Wu discusses renewable-energy capacity, a different measure. Authenticated target fragments. Sample 3 (inside k=3) cites Luccioni only and has F1 1.0; direct claim/measure alignment is a plausible gold-independent feature, not a validated selector. |
| q150 | chen2025grid, hybridcluster2024, jegham2025, li2025b, patterson2021 / 0.571 | 5 / 3 (k=3) | 0.571 / 0.571 | Jegham gives the GPT-4o projection; Patterson and secondary Hybridcluster give the GPT-3 operand, with target fragments authenticated. No saved set beats E5 F1. Samples 3–5 cite Jegham+Hybridcluster and directly cover both operands but score lower than E5 because Hybridcluster is not gold; demonstrates scorer/support divergence. |
| q171 | agl2025, glc2025 / 0.667 | 5 / 3 (k=3) | 0.667 / 0.667 | AGL directly supports capacity registration threshold; GLC describes a 30-day reporting trigger. Both target fragments authenticated. All five sets identical, so no saved same-answer improvement. |
| q086 | gao2025, guidiburden2024 / 0.000 | 5 / 3 (k=3) | 0.000 / 0.000 | Guidi capacity range and GAO new-facility examples authenticate, but neither range nor selected examples establishes the “most facilities” claim. Gold Shehabi/WPF source tags are visible; relevant target proof for WPF was not authenticated by this check. No same-answer scorer gain. |
| q156 | dodge2022, patterson2021 / 0.500 | 3 / 3 (k=5) | 0.500 / 0.500 | Patterson contains both the 2018 1.58 and later 1.59, and the GPT-3 facility value. `strubell2019` appears as a bibliography tag rather than a supplied supporting passage. E5 uses the later/different-scope 1.59; three 1.45 responses use the same citations. Two 1.44 responses have different answer values and are excluded. |
| q252 | gao2025, morrison2025 / 0.667 | 3 / 3 (k=4) | 0.667 / 0.667 | GAO cites one expert’s four years; Morrison states a separate four-year assumption for its GPUs. Both target fragments authenticated. The selected explanation asserts both facts, so dropping Morrison without changing that explanation can remove support; neither source establishes the exact population-wide 2024 average. No same-answer gain. |
| q190 | morrison2025, zschache2025 / 0.500 | 5 / 3 (k=3) | 0.667 / 0.667 | Zschache directly names CodeCarbon for inference; Morrison independently documents CodeCarbon in another study. Gold Luccioni is absent from context. Sample 3 cites Zschache only and has higher scorer F1, but Morrison can be useful corroboration; omission is not automatically a scientific improvement. |
| q134 | luccioni2025c, vanderbauwhede2024 / 1.000 | 5 / 3 (k=3) | 1.000 / 1.000 | All citations within the first three agree and score F1 1.0. Two later variants reduce reference F1; useful preservation control and not available at adaptive decision time. |

A separate gold-assisted audit found a 12-word supporting-material phrase in both the supplied context and a hash-matched PDF for **36/59 questions**. This is lexical overlap only; it is not a gold-independent selection feature or proof that the passage supports the final claim. For the other 23, overlap was not established, which does not mean evidence was absent. The per-question result is recorded in the JSON.

All 59 per-question citation sets, distributions, visibility, asset checks and generic excerpt-authentication status are in `ANSWER_CONDITIONED_CITATION_AUDIT.json`. Claim-level semantic support was specifically adjudicated for the nine noted questions (q025, q150, q171, q086, q156, q252, q190, q052, q183); the other 50 remain unadjudicated. The 100-character source match is not a replacement for that review. q156’s bibliography-only Strubell tag and q190’s absent gold source illustrate why a source tag is not a supporting passage. Targeted normalized 50-character PDF matches are documented in `TARGETED_PASSAGE_AUTHENTICATION.json`; a failed match means not established, not absent.

## Numerical intent and controls

The existing inventory covers 41 exposed nonblank numerical questions. `NUMERICAL_INTENT_CONTROLS.json` preserves their questions, source descriptions, selected values and five sample values; ten listed cases received targeted interpretation review, while the remainder are not newly source-adjudicated. q061/q112 remain genuine NA controls.

- q052 asks for the **top of a reported range**: prose says 0.06–2.9 kWh; q183 asks for the **image-generation mean**: Table 2 says 2.907 kWh, with standard deviation 3.31. Both source forms are reported, not independently derived. q052 selected 2.907 (samples: 2.907, 2.907, 2.9, 2.907, 2.9); q183 selected 2.907 (2.907, 2.907, 2.907, 2.9, 2.9). The source table fragment is authenticated; original PDF geometry was checked in the prior audit. A generic endpoint-versus-mean distinction is a testable hypothesis but q052 also says average, and no zero-regression precision rule is established.
- q004 contrasts the source-reported “over 40x” with a derived quotient; q137 and q149 ask for ratios from reported operands; q150 asks a projected annual inference/training ratio; q156 requires study/time-aligned PUE; q171 asks capacity versus a reporting average; q221 asks a difference between table values; q249 directly reports 178.97. These controls show why always rounding, always choosing the most precise number, or ignoring scope is unsafe. q004 remains unwaived.

## Confirmed historical normalization defect

The existing closed B2 audit helper `repro/m1_scn/evaluate_phase_b2.py::_norm_pdf` is lossy for comma-grouped numbers: `391,509 MWh` normalizes to `391, mwh` and `70,000 kWh` to `70, kwh`. This can make differing numeric text look equal, so earlier passage-authentication claims relying solely on that helper require caution. This observation does not establish that any particular historical option was wrong, and no frozen score or artifact was altered. The present PDF comparisons use a separate offline whitespace/comma normalization that preserves digits; it is not wired into runtime or a selector.

## Smallest next experiment

Conduct a **gold-blind, offline claim-to-passage annotation** of saved same-answer responses for q025/q150/q171/q086/q156/q252/q190, with q134 as a preservation control. Start with the 24 matching responses available before adaptive stopping; include q134’s two post-stop variants only as explicitly labeled stress cases. For each distinct explanation claim or operand, independently label whether each cited visible passage directly supports it, is useful corroboration, is topical only, conflicts in scope, or is unresolved. Hide gold references and scores until annotations are frozen; compare them afterward. Keep answers and citations fixed and do not implement selection. This tests whether features such as direct claim/operand support, question-specified scope, and qualification can explain the existing q025/q190 citation differences without penalizing q150’s valid alternative source or q252’s separately stated assumption. It costs $0 in API calls; human review time is not estimated. Any later selector or paid experiment requires a separate decision and zero-regression evaluation.

## All 59 questions: answer-conditioned evidence inventory

The 12-word match is gold-assisted and indicates only a phrase found in both context and the hash-verified PDF. `—` means no such match was established; it does not mean the supporting evidence is absent. Semantic support still requires claim-level review. Early and full oracle columns are scorer-reference F1, not scientific support.

| Q | E5 value | Adaptive k | Same answer early/full | Distinct citation sets early/full | E5 F1 | Best F1 early/full | Gold-support phrase matched |
|---|---|---:|---:|---:|---:|---:|---|
| q004 | 40 | 3 | 3/5 | 1/1 | 1.000 | 1.000/1.000 | yes |
| q008 | 0 | 3 | 3/5 | 1/1 | 1.000 | 1.000/1.000 | yes |
| q009 | [117,129] | 5 | 2/2 | 1/1 | 0.000 | 0.000/0.000 | — |
| q015 | 40000000 | 3 | 3/5 | 1/1 | 1.000 | 1.000/1.000 | yes |
| q023 | 33.33 | 3 | 3/5 | 1/1 | 1.000 | 1.000/1.000 | yes |
| q025 | 30 | 3 | 3/5 | 2/2 | 0.667 | 1.000/1.000 | yes |
| q027 | 0 | 3 | 3/5 | 1/1 | 1.000 | 1.000/1.000 | — |
| q029 | 10 | 3 | 3/5 | 1/1 | 0.500 | 0.500/0.500 | — |
| q032 | [10,50] | 3 | 3/5 | 1/1 | 1.000 | 1.000/1.000 | yes |
| q052 | 2.907 | 4 | 3/3 | 1/1 | 1.000 | 1.000/1.000 | yes |
| q056 | 1 | 3 | 3/5 | 1/1 | 1.000 | 1.000/1.000 | yes |
| q061 | is_blank | 3 | 3/5 | 1/1 | 1.000 | 1.000/1.000 | — |
| q086 | 0 | 3 | 3/5 | 2/2 | 0.000 | 0.000/0.000 | — |
| q097 | 5600000000 | 3 | 3/5 | 1/1 | 1.000 | 1.000/1.000 | — |
| q104 | 1.33 | 3 | 3/5 | 1/1 | 1.000 | 1.000/1.000 | — |
| q108 | 74 | 3 | 3/5 | 1/1 | 1.000 | 1.000/1.000 | yes |
| q112 | is_blank | 3 | 3/5 | 1/1 | 1.000 | 1.000/1.000 | — |
| q134 | [6,7] | 3 | 3/5 | 1/3 | 1.000 | 1.000/1.000 | — |
| q137 | 14.1 | 5 | 2/2 | 1/1 | 1.000 | 1.000/1.000 | yes |
| q138 | electricity generation | 4 | 3/4 | 1/1 | 0.333 | 0.333/0.333 | yes |
| q149 | 7.14 | 3 | 3/5 | 1/1 | 1.000 | 1.000/1.000 | — |
| q150 | [304,360] | 3 | 3/5 | 3/3 | 0.571 | 0.571/0.571 | — |
| q153 | 15 | 3 | 3/5 | 1/1 | 1.000 | 1.000/1.000 | yes |
| q156 | 1.45 | 5 | 3/3 | 1/1 | 0.500 | 0.500/0.500 | — |
| q171 | 100000 | 3 | 3/5 | 1/1 | 0.667 | 0.667/0.667 | yes |
| q175 | 0.10 | 3 | 3/5 | 1/1 | 1.000 | 1.000/1.000 | yes |
| q176 | transparency and accountability | 5 | 3/3 | 1/1 | 1.000 | 1.000/1.000 | — |
| q183 | 2.907 | 3 | 3/3 | 1/1 | 1.000 | 1.000/1.000 | yes |
| q189 | 1.59 | 3 | 3/5 | 1/1 | 1.000 | 1.000/1.000 | — |
| q190 | CodeCarbon | 3 | 3/5 | 2/3 | 0.500 | 0.667/0.667 | yes |
| q191 | Edward J. Markey | 3 | 3/5 | 1/1 | 1.000 | 1.000/1.000 | yes |
| q193 | 0.42 | 3 | 3/5 | 1/1 | 1.000 | 1.000/1.000 | yes |
| q219 | 3 | 3 | 3/5 | 1/1 | 1.000 | 1.000/1.000 | yes |
| q221 | 86.8 | 3 | 3/5 | 1/1 | 1.000 | 1.000/1.000 | — |
| q249 | 178.97 | 3 | 3/5 | 1/1 | 1.000 | 1.000/1.000 | yes |
| q252 | 4 | 4 | 3/3 | 1/1 | 0.667 | 0.667/0.667 | yes |
| q264 | 4 | 3 | 3/5 | 1/1 | 1.000 | 1.000/1.000 | — |
| q266 | 1.5 | 3 | 3/5 | 1/1 | 1.000 | 1.000/1.000 | yes |
| q272 | 95 | 3 | 3/5 | 1/1 | 1.000 | 1.000/1.000 | yes |
| q293 | real income effect | 4 | 3/3 | 1/1 | 1.000 | 1.000/1.000 | yes |
| q324 | 1 | 3 | 3/5 | 1/1 | 1.000 | 1.000/1.000 | yes |
| q326 | [1.2,4] | 3 | 3/5 | 1/1 | 1.000 | 1.000/1.000 | yes |
| q334 | 1 | 3 | 3/5 | 1/1 | 1.000 | 1.000/1.000 | — |
| q390 | 6.7 | 3 | 3/5 | 1/1 | 1.000 | 1.000/1.000 | yes |
| q392 | 1 | 3 | 3/5 | 1/1 | 1.000 | 1.000/1.000 | yes |
| q410 | 2007 | 3 | 3/5 | 1/1 | 1.000 | 1.000/1.000 | — |
| q415 | 75 | 3 | 3/5 | 1/1 | 1.000 | 1.000/1.000 | — |
| q416 | 0.002 | 3 | 3/5 | 1/1 | 1.000 | 1.000/1.000 | — |
| q425 | John Hennessy | 3 | 3/5 | 1/1 | 1.000 | 1.000/1.000 | yes |
| q444 | 90 | 3 | 3/5 | 1/1 | 1.000 | 1.000/1.000 | yes |
| q451 | node and system | 3 | 3/5 | 1/1 | 1.000 | 1.000/1.000 | yes |
| q471 | 1.3 | 3 | 3/5 | 1/1 | 1.000 | 1.000/1.000 | — |
| q474 | [29,49] | 3 | 3/5 | 1/1 | 1.000 | 1.000/1.000 | yes |
| q499 | 7 | 3 | 3/5 | 1/1 | 1.000 | 1.000/1.000 | yes |
| q515 | (15,14.6) | 3 | 3/4 | 1/1 | 1.000 | 1.000/1.000 | — |
| q529 | 1 | 3 | 3/5 | 1/1 | 1.000 | 1.000/1.000 | yes |
| q541 | 8 | 3 | 3/5 | 1/1 | 1.000 | 1.000/1.000 | yes |
| q555 | 2 | 3 | 3/5 | 1/1 | 1.000 | 1.000/1.000 | — |
| q574 | 1 | 3 | 3/5 | 1/1 | 1.000 | 1.000/1.000 | yes |
