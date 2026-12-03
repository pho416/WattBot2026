# Paired outcome analysis

## B versus BD

Eight questions were ties with identical scored outcomes. q296 was the sole paired win for BD: B emitted `is_blank` with blank citation and scored 0.05 on the official row; BD emitted `0` with `luccioni2025a`, matching ground truth `0`, and scored 1.0. This changed one false abstention into a correct answer and citation. This is an observed paired result; it does not by itself prove that the added lexical/completion evidence caused the answer change. The retrieval trace shows BD had supplemental evidence and the same frozen question/planner, but attribution remains mechanism-consistent rather than causal.

q519 was wrong under every arm: generated `0.8` versus reference `0.64`, with the same `erben2023` citation. Hybrid/table arms did not correct this numerical error. No treatment introduced an additional incorrect answer relative to B in this cohort.

## BD versus BF

All ten rows tie and all BF request hashes equal BD. BF reused BD responses. No incremental table effect or answer-quality contrast was measured.

## Caution

The cohort is a small development sample selected from a frozen eligible pool. One changed question is directional evidence only; it cannot establish generalization or causal retrieval benefit. The scorer's citation-document overlap is not a claim-level scientific support audit.
