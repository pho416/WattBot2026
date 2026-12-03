# Native evaluation readiness (no paid call made in Stage 12)

## Recommended paid follow-up (smallest)
**BD_C2_V on q565 only.** This is one physical request whose exact body is frozen in `ablation_O_v1_df120/ABLATION_BODIES.jsonl.gz` (arm `BD_C2_V`, 2,066 B larger than BD_C2).
- **Question:** does the native model choose a scope given both scoped figure records, and which one?
- **What it can show:** a single run measures only this design case. It cannot establish generalization.
- **Pairing:** compare against the archived BD_C2 q565 response, which abstained, under the same planner, contract, model and decoding.
- **Noise:** add a second BD_C2 call or a repeat of BD_C2_V to size nondeterminism, which earlier proved real on q220.

## Not ready / not recommended
- **BD_C2_O:** failed independent validation (0 answer-evidence additions; up to 24 non-gold insertions). Do not spend on it.
- **BD_C2_T:** not created (BF adds only redundant values).
- **q220:** both operands are already in BD_C2. A paid rerun of BD_C2 would test reasoning and distractor handling, not evidence recovery.
- **q511:** no figure evidence possible locally (raster).

## Prerequisite before any promotion
An untouched-cohort A/BD/BD_C2/BD_C2_V comparison. V must trigger on at least one independent figure question before it can be credited.
