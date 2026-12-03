# q221 and q293 root cause (offline, zero paid calls)

## q221 (historical 1.000 -> fresh 0.050, abstained 3/3)
Earliest boundary where necessary evidence was lost: **the P0 planner output** (before retrieval).
| boundary | historical | fresh (this evaluation) |
|---|---|---|
| P0 call | valid targeted plan from saved cache: `BLOOM pre-training energy MWh`, `BLOOM model training energy consumption`, `BLOOM pre-training energy megawatt-hours` | live P0 ended `finish_reason=length`, content empty (all 256 completion tokens were reasoning); guarded repair fired (`verbatim_fallback` -> `deterministic_clause_fallback`): verbatim question + two clause queries (`Two documents report pre-training energy of BLOOM model disagree By ...`) |
| P1 | not eligible (branch B5_base) | not eligible (cache miss, none expected) |
| CP context | 99,635 B wire, 65 source blocks, 22 distinct sources, **includes luccioni2025c (a gold citation)**, 21 MWh mentions | 72,338 B, 53 blocks, 20 distinct sources, **luccioni2025c absent**, 5 MWh mentions |
| recovery | gao2025:sec21:p44, cottier2024:sec5:p5:s130 | identical recovery nodes (so recovery is not the divergence) |
| RAFR | fallback (not triggered) | fallback |
| M1 | 4 of 4 observed historical samples answered 86.8 with luccioni2025c + gao2025 | 3/3 abstained (`is_blank`): the retrieved context did not contain the second operand's source |
Control: building with the saved P0 queries reproduces the historical request exactly (sha 198d9cef = historical cp_unpinned), so the divergence is fully attributable to the P0 plan. The fresh queries are verbose natural-language clauses and pull a different dense/fusion set; the gold source never enters the context, and the abstention is then the correct response to the evidence shown. Not a selector, E5 or Layer 2 failure (all 3 samples agree; Layer 2 skipped on abstention as designed).

## q293 (historical 1.000 -> fresh 0.250, 'income effect' 3/4)
- CP-context parity: **True** (final CP request equals historical). Complete effective M1-request parity: **False**: candidate_v2 appends the Scope v2 "Scope and citation discipline" section to the system message; every non-message field is identical (verified; `enabled=False` reproduces the original request byte-for-byte).
- Candidates: fresh `income effect` x3, `real income effect` x1 (sample 2). The precise gold answer **was generated but not selected** (selection failure: 3-vote quorum on the wrong string). All four explanations quote "real income effect" from the context; three then answer with the two-word form because the question asks for a "two-word economic term" and 'real income effect' has three words (gold labels the three-word form).
- Historical samples (original prompt, same request): `real income effect` 3 of 5, `income effect` 2 of 5, so the original prompt reached the correct quorum.
- Attribution: 3/5 vs 1/4 is not statistically separable (Fisher exact p ~ 0.5). The data are consistent with sampling variance and also with a Scope v2 effect (its emphasis on matching the requested form); they do not prove either. Because the CP context is identical, retrieval, packing, recovery and planner are excluded.

## q134 and q056 (citation-only regressions)
- q134 (1.000 -> 0.900): historical P0 was truncated and repaired; fresh P0 was valid (3 keyword queries). Different context (parity False); all 3 fresh samples cite the same set (chen2025grid extra, luccioni2025c missing): **no representative-selection opportunity**.
- q056 (1.000 -> 0.933): same pattern as q221 reversed: historical valid P0, fresh truncated -> fallback queries; all 3 samples miss tokenpowerbench2025: **no representative opportunity**.
