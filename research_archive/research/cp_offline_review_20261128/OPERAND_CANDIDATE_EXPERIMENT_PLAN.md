# Structured operand candidate-generation feasibility: offline preparation

Status: **PREPARED ONLY.** No inference, live prompt change, runtime verifier, automatic answer or operand selection, citation rewriting, numerical canonicalization, paid calls or Stage 19. This is an explicitly requested feasibility plan using existing shadow components; it does not reopen the closed operand-organization workstream for deployment. PRV + R_v2_tbl remains fallback and CP is the frozen experimental request context; q004 is unwaived and the four documented displacement exceptions and q057 reservation remain untouched.

## Question and boundaries

Can existing ECLL demand/ledger and the existing corrected source-block and operand extraction expose **all materially competing source-grounded numeric facts**, their roles, scopes and qualifiers, without deciding which operands produce the final answer? This is a candidate-generation and representation feasibility question, not a verification or scoring architecture. Use the existing `repro/stage18b/demand_manifest.py`, `repro/stage18b/evidence_ledger.py`, corrected `repro/post_oracle/operand_organization.py` and saved CP bodies. ECLL and the organizer remain shadow-only. Do not alter CP, rerun M1, enable automatic selection, select using gold, introduce a new retriever, or tune Top-K heuristics.

Existing results bound the hypothesis: on seven diagnostic questions, the unbounded existing scanner covered 13/17 annotated occurrences; role-aware Top-8 covered 9/17 and Top-16 10/17. q009/q029 and q150 did not have complete bounded sets; four missing occurrences in the unbounded scanner require diagnosis beyond ranking. These are small exposed, post hoc findings, not independent recall guarantees.

## Cohorts and freezing

1. Primary *diagnostic* nine exposed `CrossPaper=1` cases: q009, q029, q056, q086, q134, q149, q150, q156, q221. q056/q086 are qualitative controls, not forced into numeric roles. q009/q029 remain HOLD for live inference; their inclusion here authorizes offline diagnostic analysis only.
2. Other 51 exposed CP cases are preservation controls, including q004, q052/q183, q176, q252, visual cases and both genuine NA cases. No reserved questions. Separate seven numeric cross-paper cases from the two qualitative ones when reporting recall.
3. Freeze the full CP request identity, exact question, source IDs and ordering before generating. Generate candidates solely from the question, its supplied evidence and previously captured non-gold runtime receipts. Do not pass gold answers, gold reference lists, source-label judgments, expected operands or scores into candidate generation. Store a read-only generation artifact and hash before accessing review annotations.
4. Prepare independent synthetic fixtures for ordered division/subtraction, unit conversion vs incompatible rates, years, extrema/mean, reported vs derived, approximate endpoints, value–unit distance, same number in conflicting sources and genuine ambiguity. Fixtures are separate from 60-case results and cannot establish generalization.

## Candidate representation and comparison

Reuse existing source-grounded fields: raw value, raw unit, exact source ID and existing text offset/excerpt, local qualifier and time/entity/metric where explicitly supported; represent a role as proposed or unknown with evidence, not as a selected final operand. Preserve alternatives and unresolved ambiguity; do not equate unit match, citation ID or extracted text with entailment. Record values embedded in tables/visual observations with their available context and mark missing geometry or OCR as unknown. The full CP original context remains authoritative.

Compare pre-existing unbounded shadow output as diagnostic baseline with any already-recorded demand/ledger annotations. No change to global/role-aware Top-8/16, no newly imposed truncation, no question-ID rules, no hidden source substitutions. If a current component cannot express a field or fails to extract a fact, record a gap rather than constructing a duplicate architecture or inferring an operand. Measure serialized bytes and candidate volume, and explicitly report where full candidate material cannot fit; do not evict CP evidence or present a bounded sample as exhaustive.

## Annotation, metrics and gates

After generation is frozen, reviewers independently annotate each available required operand and a competing plausible fact with source span, entity, statistic, temporal/geographic scope, units, qualifier, direction/order, and whether the question supports one unique assignment. Adjudicate disagreements and mark unresolvable cases; treat missing source evidence as absent, not extraction failure. The package's gold-assisted review excerpts are for reviewers only and must never feed generation.

Report occurrence recall with denominators, complete required-role-set coverage per case, competing-fact and qualifier preservation, source/offset exactness, false source attribution, role/order correctness conditional on an unambiguous annotated role, unsupported-role rate, true ambiguity retained, candidates per question and bytes. Separately report extraction failure, representation gap and genuinely absent evidence. Report per-case losses and all 51 controls; no hidden exclusions or scoring by answer correctness alone.

A reason to consider further research requires improved full-set/role coverage over the already-saved unbounded shadow view, demonstrably correct source attribution, preserved ambiguity and competing facts, no claim of support from mere source IDs, and feasible size without removing native evidence. Any proposed changes to extraction, representation, runtime integration or paid study require a separate review and authorization. On failure, retain frozen CP and document the gap; no automatic next experiment.
