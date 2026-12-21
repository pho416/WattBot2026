# Operand allocation under matched shadow budgets

Status: **SHADOW ONLY — no screening manifest prepared.** CP and the provisional backbone are unchanged; no paid call, automatic verification, answer rewrite, zero-touch exposure or Stage 19. The q057 uncertain reservation remains $0.008842312.

## Method and scope

The existing operand organizer extracts an unbounded diagnostic candidate pool from each of the 60 saved, exposed CP requests. Local value–unit context is now limited around each occurrence and divided at midpoints between nearby value/unit mentions; source quote and full unbounded candidates remain available. Lexical scope and qualifier cues are explicitly unverified and never become bound roles. For example, the q029 1.8 passage retains both “excluding” and “as high as”. A synthetic two-number test checks that its first qualifier does not bleed into a second number, but lexical windows cannot prove semantic association and can miss distant or table-based context.

The existing organizer also provides a shadow-only allocator. Global allocation follows existing candidate ranking; role-aware allocation round-robins lexical matches to heuristic question fragments, with source/value/unit diversity before repeated mentions. All selected roles remain **unassigned**. This is an inspection ranking, not semantic validation or a production selector. Its diversity preference can omit same-valued mentions with different context at a fixed budget; the unbounded pool retains those alternatives. Questions with no usable role fragments fall back to global ordering.

Each strategy uses the same serialized candidate-list byte ceiling of 16,000 bytes per question and is compared at 8 and 16 item ceilings. The byte accounting includes the actual selected JSON list and diagnostic fields; actual consumption can differ below the shared ceiling. The 60 frozen CP request hashes were verified. Seven previously exposed, manually selected diagnostic cases contain 17 source/value labels used **only after allocation**, not by either allocator. These labels and thresholds were inspected during refinement; the resulting comparison is exploratory, not an independent recall estimate. Source/value occurrence does not establish that an operand's metric, year, scope or role is correct.

| View | Mean selected / 60 | Mean serialized bytes | Mean distinct docs | Diagnostic occurrences retained |
|---|---:|---:|---:|---:|
| Global top 8 | 7.67 | 7,827 | 2.90 | 4/17 |
| Role-aware, max 8 | 7.67 | 7,858 | 3.13 | 9/17 |
| Global top 16 | 14.45 | 14,486 | 4.18 | 7/17 |
| Role-aware, max 16 | 14.43 | 14,526 | 4.52 | 10/17 |
| Unbounded heuristic pool | — | — | — | 13/17 |

The unbounded reference is itself incomplete: the four q156/q221 diagnostic entries were not extracted by this scanner. It is a diagnostic ceiling on this heuristic's candidates, not a gold evidence universe.

## Priority cases and controls

* **q009:** the unbounded pool contains all three tested Jegham mentions. Global 8 retains none; role-aware 8 retains the 35,000-household mention; role-aware 16 retains that and 1,287 MWh but misses 377,685 MWh. This does not form a complete household-energy benchmark or prove which study the question intends.
* **q029:** global 8/16 retain AWS 0.18; role-aware 8/16 retain AWS 0.18 and the competing Talukder 1.8, but **miss Li 3.14**. This can reinforce the already observed 10 answer and fails to preserve the important alternative in the bounded view. The unbounded pool contains all three. Same-unit grouping is not proof that any value has the required role or that sources are comparable.
* **q150:** role-aware 8 retains the projected lower estimate and GPT-3 training value, unlike global 8; both 16-item views retain those two. Neither bounded view retains the upper projected estimate. The question fragment keeps GPT-4o 2025 inference distinct from GPT-3 training, but the allocator does not verify or assign those roles.
* **q137 and q149:** both allocations retain both selected q137 diagnostic values; role-aware allocation retains both q149 values where global retains one. These are successful-answer controls, not proof of unchanged model outcomes.
* **q156 and q221:** neither target pair is recovered by the unbounded heuristic extraction, so no bounded ranking can solve their table/source binding gaps. Across all 60 questions, candidate-count and byte-budget checks ran; semantic target labels were available for only these seven diagnostic questions.

Although role-aware ranking retains more labeled occurrences in this small, exposed set, it does not recover complete diagnostic sets for q009, q029 or q150, and q029 risks hiding a competing value. The result does **not** establish a meaningful deployable benefit or justify a paid screening manifest. Further offline work should address candidate extraction, role/scope evidence and ambiguity preservation before any screening proposal.

## Validation and guards

Focused component tests: 42 passed. The broader suite reported 46 passed and one existing visual-test failure, recorded separately in `VISUAL_TEST_FAILURE.md`; the visual pipeline was not changed. Full details and selected candidate views are in `ALLOCATION_EVALUATION.json`. q004 remains unwaived; q052/q183 precision regressions and the four accepted evidence displacement exceptions remain unresolved.
