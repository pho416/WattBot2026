# Stage 18C — ECLL Module 3 Relational Evidence Bundles & Packer V2 Shadow Comparison

## 1. Architecture & Guarantees (`repro/stage18c/evidence_bundles.py`)
- Implements demand-linked relational bundle selection using:
  $$U(S) = \alpha C(S) + \beta R(S) + \gamma K(S) - \lambda D(S)$$
- Operates strictly as an **opt-in shadow path** alongside canonical `fusion_preserving_select_and_pack_v2` under identical `supplemental_byte_budget=20_000` and `max_supplemental_spans=16`.
- Enforced ECLL guarantees (verified in `tests/test_stage18c_retrieval_bundles.py`):
  - `replaces_canonical_packer_v2 = False`
  - `rejects_incomplete_metadata = False` (nodes with missing entity/metric/unit remain selectable with `relation_status="unknown"`)
  - `forces_abstention = False`
  - `merges_conflicting_facts = False` (different documents may form compatible bundles; same-document nodes are not assumed compatible).

## 2. Empirical Validation of $U(S)$ Components (77q Cohort, `STAGE18C_PACKER_COMPARISON.csv`)

Evaluated on `T4b_depth192_tbl2` candidates (identical 77q input to both Packer V2 and the shadow bundle selector):

| Selector / Weight Ablation | 49q Group Recall | Mean Bytes Used (Cap 20KB) | Mean Off-Gold Spans | Mean $U$ / $C$ / $K$ / $D$ | `q469` Hard Guard |
|---|---:|---:|---:|---|---|
| **Canonical Packer V2** | `0.7091` | `14,515.1` | `11.22` | N/A | **PASS (`2/2`)** |
| Shadow Bundle `balanced_full` ($\alpha=.35,\beta=.35,\gamma=.25,\lambda=.20$) | `0.7273` (+0.0182) | `12,613.6` (-13.1%) | `8.66` (-22.8%) | `0.69 / 0.92 / 0.72 / 0.04` | **FAIL (`1/2`)** |
| Shadow Bundle `ablation_no_K_no_D` ($\alpha=.50,\beta=.50,0,0$) | `0.7273` | `12,254.9` | `8.64` | — | **FAIL (`1/2`)** |
| Shadow Bundle `ablation_no_D` ($\alpha=.35,\beta=.35,\gamma=.25,0$) | `0.7273` | `12,473.2` | `8.74` | — | **FAIL (`1/2`)** |
| Shadow Bundle `ablation_relevance_only` ($0,\beta=1.0,0,0$) | `0.7273` | `12,060.9` | `8.61` | — | **FAIL (`1/2`)** |

## 3. Honest Empirical Findings
1. **Aggregate metrics improved, but `q469` regressed:** Shadow bundle selection improved 49q judged group recall (`+1.82%` on `T4b`, `+7.27%` on `T3`), reduced packed bytes by `13.1%`, and cut off-gold spans by `22.8%`, **but failed `q469` (`1/2`)** because it used only cross-query `agg_rank` rather than Packer V2's per-sub-query rank protection.
2. **$U(S)$ weight ablation result:** `ablation_relevance_only` matched `balanced_full` on 49q group recall (`0.7273`) with slightly lower bytes and off-gold spans — demonstrating that the initial heuristic $K(S)$ and $D(S)$ terms are **not yet proven optimal** and must NOT be treated as validated improvements over Packer V2.
3. **Decision:** Keep canonical **Packer V2** as the active packer; retain `select_relational_bundle_shadow` strictly as an **opt-in shadow research component** until per-sub-query rank protection is incorporated so `q469` passes.
