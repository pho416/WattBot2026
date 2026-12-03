# Proposed independently labeled scientific QA set — design only

Do not access, sample, search for or inspect the protected train questions. The existing development/holdout contamination audit found at least 240/245 train questions with prior question-text artifacts and at most five not yet found; none is certified untouched, and the original 15 remain protected. Construct a new set from a separately acquired, licensed scientific corpus that is not the current training/evaluation pool. Establish non-overlap using document identifiers and content hashes, near-duplicate checks, publication/version dates and a sealed custodian workflow; do not reveal protected questions or labels while doing so. Whether a usable independent corpus exists remains unverified.

A proposed 120-item initial set, with one primary stratum per item and additional nonexclusive tags:

- 30 cross-document arithmetic/operand-scope questions;
- 20 numerical statistic, reporting-form and precision questions;
- 20 source attribution and direct/secondary provenance questions;
- 20 underspecified, competing-interpretation or explicitly unanswerable questions;
- 15 textual/boolean/categorical controls;
- 15 table or figure-based questions with independently verified geometry and source provenance.

Split by document family/source rather than paraphrase so source passages and derived variants cannot leak across development and locked test; choose domains and actual strata only after source feasibility review. Include source-grounded alternative valid answers and reference sets, uncertainty in numerical assumptions, meaningful NA and distractors. Each item stores original source version, passage/image span or table row+column, question, required roles, units, scope, qualifier, answer variants, reference alternatives and evidence of derivation. Do not use a scorer's existing gold to generate notes.

Two independent domain annotators create/verify each answer and support, blind to CP predictions; adjudicate disagreement with a third reviewer, document unresolved ambiguity and preserve disagreements. Before model access, preregister the locked split and metric: answer accuracy, semantic source support, citation precision/recall, calibration/abstention, plus official F1 only as a separate compatibility metric. Deduplicate and audit contaminated items with a third-party custodian. Construct development, annotation and locked evaluation artifacts separately; freeze protocols, sample sizes and analysis before inference. Keep the locked set inaccessible until separate approval.

This is a proposal only: no external sources were accessed, questions authored or labeled, annotators engaged, model run, protected content inspected, or budget committed. Human annotation and document licensing costs are unknown. A separate review is required to choose the corpus and fund construction.
