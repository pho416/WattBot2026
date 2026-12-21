# Authoritative pipeline lineage: 59 exposed questions

The verified **0.9428974979822438** is an **offline replay** of Exact Adaptive E5 over 295 saved responses to 59 pinned Frozen CP requests. It is not a measured live adaptive run or a candidate_v2 score. The result, 189-sample replay and official F1 evaluation are recorded in `outputs/research/e5_aggregation_audit_20261129/E5_BASELINE_REPRODUCTION.json` and `outputs/research/cp_full60_stability_prep_20261128/ADAPTIVE_E5_BACKBONE_FROZEN.json`. `STABILITY_59_F1_RESULTS.json` holds all ordered samples, grounded parsed responses and scores. Thirty-eight of the 80 reused pool observations lack provider response IDs, so their independence is not established. q057 is excluded and its liability remains counted once.

**B5 remains part of the lineage**, including depth-192 fusion, R1-C unit recovery, Packer V2 and conditional protected post-pack expansion. The complete historical B5 runner is not a runtime requirement: its effective transformations and inputs must be reproduced. **P0 remains required as the original planner behavior/input**: it is the historical Stage 17 query planner, not the P arm or a prompt variant. It supplies 1–3 queries with a 256-token output limit, temperature zero and omitted reasoning field. The final offline builders reused Gate 3's P0 query cache. Guarded repair supplements P0; it does not replace it. A fresh-input implementation needs a compatible P0 producer (or an equivalently authenticated runtime input), not the old saved research cache.

## Authenticated backwards trace

`REQUEST_LINEAGE_59Q.json` records each selected sample, all five sample source locations and request hashes, source body branch, P-arm rebuild evidence, recovered node IDs, visual-record presence and final hashes. This audit independently checked the saved raw contents and pinned request SHA against all **295/295** referenced source records and recomputed all 59 pinned and unpinned body digests. The score computed from the selected intact saved responses is 0.9428974979822438. Candidate source files and their SHA-256s are included in the JSON. The independent official scorer audit reported all 295 individually rescored. This audit did not rescore gold labels or execute inference.

1. **Parser, grounding, scoring:** `repro/m1_scn/score_full60_stability.py` runs `repro/stage15/stage15_runner.py:parse_native_answer(..., deterministic_v2=True)`, then `repro/stage17/submit_pipeline.py:validate_and_ground_citations` against visible `[ref_id=...]` sources and the metadata index. It stores parsed fields and evaluates answer, document citation F1 and abstention using `Score.py`; the official score is 0.75 answer + 0.20 citation F1 + 0.05 NA. Its result artifact is JSON; this replay does not establish a production submission-CSV execution. The frozen parser and scorer must remain unchanged.
2. **Selection:** `repro/m1_scn/replay_adaptive_e5.py:_replay_policy` consumes saved samples in their original order. Three identical parsed `answer_value` strings stop the replay; the first matching intact response supplies answer and citations. If five give no 3-vote cluster, sample 1 is selected. The 59 answers matched fixed-five majority; 189 of the 295 observations were consumed by the replay. This is a simulation over existing calls.
3. **Generation:** each pinned body uses `deepseek/deepseek-v4.1-flash-1017`, `temperature=0`, `max_tokens=8192`, `reasoning={"effort":"medium"}`, `stream=false`, `usage.include=true`, and `provider={"allow_fallbacks":false,"only":["wafer/us"],"max_price":{"prompt":0.036,"completion":0.5,"request":0}}`; `top_p` and `response_format` are absent. The exact system and user messages are in `FROZEN_60_PINNED_REQUESTS.jsonl.gz`. Each selected source and all pool provenance are linked in the per-question JSON. Reused responses are traced to their original raw records, not assumed independent from their inventory labels.
4. **Final construction:** `repro/post_oracle/audit_placement_offline.py` chooses a P-rebuilt base if one exists, otherwise the B5 body, reruns `_apply_rv2_over_base` with table and child-descent both enabled, adds available V1 evidence, and calls `relocate_post_cue_evidence`. `candidate_requests.jsonl.gz` records the resulting `child_plus_placement` body; the pinned requests preserve its messages and add the Wafer route/price pin. The separate canonical post-retrieval fixture replay matches **59/59** complete pinned requests. **39/59** final requests differ from the table-only/original-placement backbone; this is a combined difference and does not isolate child descent from relocation.
5. **Recovery:** `_apply_rv2_over_base` calls `run_selective_evidence_recovery` with table-header v2 and child-descent v2 enabled, a 4,500-byte separate budget, up to three spans and a 256,000-byte total request limit. **31/59** have at least one selected recovery node. The recovery uses runtime-visible source IDs/text, question/unit and a read-only FTS index; it does not require gold. Historical reconstruction supplies B5 `node_ids` where recorded, otherwise `[]`; just 22 of 59 fixture rows recorded that field. Thus selected-node reproducibility is established for the saved inputs, not full fresh retrieval identity parity.
6. **Visual:** B5 records were loaded from the initial B5 build and, where present, overwritten by the later RAFR reconciliation records. There are 22 reconciled B5 records in the 59-source map, including five whose final base is subsequently replaced by a P-arm body. The 20 P-rebuilt records report 4 RAFR `enriched` and 16 `fallback`. Four final constructions have saved V1 evidence records. Absence of a saved V1 record does not prove that a fresh visual decision would be negative. RAFR/A1-E0 and V1 are conditional, distinct stages; the mere availability of optional V6 is not evidence that V6 ran in the best result.
7. **B5 and rebuilt P:** `repro/stage18f/prepare_60q_a_vs_b5.py` builds B5 as depth-192 lexical/fusion candidates, R1-C unit regex, V2 packer and 4 KB protected expansion; it calls `Builder.build`, takes `BD_C2`, applies figure ties and unified post-retrieval processing. `repro/post_oracle/run_targeted_prv_checks.py` uses the same depth-192/R1-C/packer/protected sequence to rebuild P with repaired queries and RAFR configured; these rebuilt requests replace the inherited base on **20/59** questions. Their reported repair sources are 15 deterministic fallbacks, one deterministic fallback after P1 rejection, and four guarded eligible P1 receipts. The other 39 use B5 bases: 22 original B5 bodies and 17 reconciliation overrides. Rebuilt P bodies are not simply the original B5 bytes; B5 is their construction lineage.
8. **Planning:** the original B5 preparation reads `planner_cache_validate.jsonl`, the saved Stage 17 P0 outputs. `repro/stage18b/planner_controls.py:build_planner_request/parse_planner_content` defines P0; `repro/post_oracle/guarded_planner.py:apply_guarded_planner_repair` conditionally adds accepted queries while preserving originals. The P rebuild trace shows where cached P1 or deterministic fallback was used; it does not prove every future P0/P1 producer is operational in the current native CLI.

## Component inventory and three architectures

The full input/output, trigger, implementation, evidence and status inventory is in `ACTIVE_COMPONENT_MANIFEST.json`. S prioritization, B operand organization and numerical canonicalization were held; oracle gold-selected requests were diagnostics, not this pipeline. Original C, chunked extraction, DeepSeek Pro, cross-model E5 and adjudication are excluded challengers, not candidate_v2 layers.

### A. Current canonical native candidate

```mermaid
flowchart LR
 CLI[Official CLI, default candidate] --> N[Native Kohaku planner and retrieval]
 N --> M[Native answer/proof path]
 M --> G[Native citation checks and serializer]
 G --> O[Output]
```

This is the current production default and is **not** the authenticated Frozen CP + Exact E5 evaluation contract.

### B. Best verified Frozen CP + Exact Adaptive E5

```mermaid
flowchart LR
 P0[P0 cached queries] --> GP[Conditional guarded P repair]
 GP --> B5[B5: depth 192 + R1-C + V2 packer + protected expansion]
 B5 --> C2[BD_C2 and figure ties]
 C2 --> RAFR[Conditional RAFR A1-E0]
 RAFR --> RV[R-v2 table + child recovery]
 RV --> V1[Conditional saved V1 evidence]
 V1 --> PL[Pre-cue placement and Wafer pin]
 PL --> M1[Original Flash M1 saved samples]
 M1 --> PG[Frozen parser and citation grounder]
 PG --> E5[Offline Exact Adaptive E5 replay]
 E5 --> SCORE[Official F1 scorer]
```

For the saved 59, the first portion is a mixed lineage of reused/reconciled B5 and P-rebuilt requests; diagram arrows do not imply fresh execution in the final replay.

### C. Target candidate_v2 (not fully verified)

```mermaid
flowchart LR
 CP[Architecture B Frozen CP construction] --> S[Original M1 plus Scope v2 addendum]
 S --> G[Frozen parser and grounder]
 G --> T[Tolerance-aware E5: complete-link 0.002]
 T --> L[Conditional one-call answer-locked citation verifier]
 L --> F[Frozen serialization]
```

This target changes only the requested three layers; its full integrated score is unavailable.

## Eight commits and remaining work

`CANONICAL_COMMIT_RECONCILIATION.json` classifies the eight without modification. The exact E5 primitive (`a7184e3`) and fusion packing (`3c97588`) implement necessary behaviors; post-retrieval packing (`9461001`), planner repair (`c952c05`), recovery (`6fe98fc`), protected expansion (`0589df2`) and their composition (`af8572e`) are required for the relevant branches. The native retrieval identity adapter (`c8de30a`) is **UNVERIFIED** as an equivalent B5 visible-node/rank producer; its presence must not be mistaken for authenticated B5 retrieval. Port tests and historical fixture parity do not prove a complete live canonical implementation.

The smallest remaining path is in `MINIMAL_REMAINING_INTEGRATION_PLAN.md`: reproduce P0 and optional guarded P1 behavior, connect depth-192 ranked retrieval and the existing packer/renderer, implement/port actual conditional RAFR and V1 interfaces, bind the existing canonical recovery and placement to the authentic effective request, and wire Exact E5 and candidate_v2 through the existing provider/budget/parser/serializer. The complete historical research runner itself, held strategies, gold-assisted diagnostics and unrelated challengers should not be promoted.

No code was modified and no calls or local inference occurred. The 15 protected questions were excluded, Stage 19 was not accessed, and committed spend remains $0.651491041 under the $0.750 cap.
