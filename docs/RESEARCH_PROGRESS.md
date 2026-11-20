# Research progress

## Retrieval and source evidence

The submitted KohakuRAG source-native path is retained as the canonical
retrieval backbone. The workspace includes a pinned native KVault index and
separate BM25/BGE research indexes. Source hashes and corpus fingerprints bind
the native index to the 122-PDF corpus. Structured table geometry is available
only where authenticated extraction provides it; flattened text is not treated
as an authenticated row/header/cell mapping.

Semantic recovery was changed into an optional post-failure evidence-recovery
mechanism. It must not gate baseline generation or veto an already accepted
baseline answer. Existing page recovery and source-hash checks are retained.

## Native versus proof experiments

On a frozen exposed 20-question development cohort, the authentic saved native
answers scored 11/20 (official 0.5892), while source-bound proof replay before
the additional operand-role verifier scored 15/20 (official 0.7825). The
operand-role verifier caused seven proof outputs to be rejected on that exposed
cohort and did not block an incorrect answer there; this replay evidence led to
an isolated proof-only experiment, not automatic promotion. The frozen replay
is not a fresh model evaluation.

Stage 8A compared Stage 7A native, Stage 7B mandatory proof, and a deterministic
native-first/proof-on-abstention selection over frozen records. The selective
counterfactual scored 15/20, citation F1 0.8750, official 0.7875 (Boolean
normalization was separately measured at 16/20 and 0.8250). It preserved a
nonblank native record and selected proof only for native abstentions. This is
an exposed-cohort result, not proof of generalization.

## Stage 7A/7B and Stage 8B

Stage 7A's 20-question DeepSeek native arm scored 12/20, citation F1 0.7250,
official 0.6450. Stage 7B used those same frozen native responses as the control
and generated fresh Scientific Proof responses on the same evidence; it scored
14/20, citation F1 0.7000, official 0.7150. Historical proof-only replay
scores from different model responses are diagnostic, not a paired control.

Stage 8B compared three native-only prompt/evidence arms on 12 fresh development
questions using shared retrieval per question:

| Arm | Answers correct | Citation F1 | Official score | False abstentions |
|---|---:|---:|---:|---:|
| A — original native context and prompt | 11/12 | 0.8667 | 0.910833 | 1 |
| B — source locators | 9/12 | 0.7222 | 0.756944 | 3 |
| C — source locators and question-aware prompt | 9/12 | 0.7222 | 0.756944 | 3 |

The actual run used 48 provider requests (12 shared planners, 36 native
generations) and billed USD 0.040866620. B and C are not promoted. The run
receipt and per-question results are in the ignored
`outputs/research/stage8c_fresh_abc/runs/run_stage8c_abc_20261120T172445Z_703a1ca2/`
directory on the originating workstation; a normal clone does not contain those
outputs.

## Limits and status

- The cohorts are small and repeatedly exposed development samples. They do not
  establish full-dataset accuracy or statistical superiority.
- Citation F1 measures document IDs; it does not independently verify every
  scientific claim.
- A score match does not prove source support. Table binding, measurement scope,
  unit semantics, and relation reasoning remain known risk areas.
- The native-first route and semantic recovery remain opt-in; no automatic
  production promotion was made.
- Predictions, labels, raw provider receipts, and budget journals are ignored
  local artifacts. Do not reconstruct missing receipts or include labels in
  prompts.
