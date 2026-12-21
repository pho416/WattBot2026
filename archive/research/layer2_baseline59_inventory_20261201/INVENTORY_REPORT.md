# Baseline 59 Layer 2 inventory and offline cost preflight

## Executive summary

The patched trigger selects **14/59**. Buckets: `{'DISJOINT': 2, 'SUPERSET_ONLY': 4, 'MIXED_OVERLAP': 4, 'EXACT_MATCH': 4}`. The gold-assisted subtractive oracle’s maximum gain is **+0.419048 raw points**, or **+0.007103 mean over 59**. There are **4 exact matches** with no upside and **8 positive-upside cases**. Current citation credit across triggered cases is 1.680952 raw points; the maximum loss from a nonempty subset is 1.147619 raw points.

All 14 triggered packets: calibrated expected **$0.027527501**, 1.35× input/full-output scenario **$0.038268476**. Four not previously tested on the same Baseline E5 responses: expected **$0.008432898**, scenario **$0.011700512**. Remaining headroom under $0.750 is **$0.102931843**. These are estimates, not guaranteed ceilings.

**Important implementation boundary:** `citation_lock.apply_citation_proposal` supports both ADD and REMOVE. This audit’s remove-only oracle is a counterfactual, not a guarantee that the existing runtime is subtractive. A live subtractive-only screen requires a host-enforced prohibition on ADD, separate review, and explicit authorization. Gold-based pruning is an unattainable upper bound unless semantic support can be established without gold.

## Scope, parity and scorer

The 59 selected IDs were asserted unique and disjoint from all 15 IDs in the historical strict-zero-touch accounting metadata. No protected question text, labels or Stage 19 data were read. All 59 selected Baseline raw outputs were re-parsed, grounded against visible source IDs and metadata, and rescored; each score matched its saved Baseline score. Historical source selection was verified from the recorded E5 prefix.

Tolerance 0.002 yields **0 wins / 59 ties / 0 losses**, but selected responses are **not identical**: `[{'qid': 'q137', 'baseline_index': 1, 'tolerance_index': 2, 'baseline_value': '14.1', 'tolerance_value': '14', 'baseline_refs': "['li2025b']", 'tolerance_refs': "['li2025b']", 'baseline_score': 1.0, 'tolerance_score': 1.0}]`. q137 remains a single-citation skip under both responses and retains the same score/citation, so the trigger inventory is unchanged for that case.

`Score.py:287–370` computes the answer-value and abstention bits; `Score.py:175–193,545–559` uses citation F1 for the default headline score: **0.75 × answer correctness + 0.20 × citation F1 + 0.05 × NA correctness**, with citation credit independent of answer correctness. `row_bits()["ref"]` itself is Jaccard and is not the default headline citation component. For `is_blank`, `ref_prf` treats the literal as a canonical reference token; a nonempty nonblank citation cannot match it. The lock forbids removing all citations from a nonblank answer, so a disjoint/empty-gold oracle retains an arbitrary existing citation and gains zero.

## Trigger accounting: all 59

A single primary skip reason is assigned in order: blank answer, `na_blanked`, zero citations, one citation, malformed/other. Trigger uses the actual associated grounding receipt.

Counts: `{'1 grounded citation': 43, 'triggered': 14, 'answer_value is_blank': 2}`. Raw outputs with at least two distinct source IDs but blocked after grounding: **0**.

| QID | Grounded answer value | Grounded citations | Trigger | Primary reason |
|---|---|---|---|---|
| q004 | `40` | `['luccioni2025c']` | False | 1 grounded citation |
| q008 | `0` | `['jegham2025']` | False | 1 grounded citation |
| q009 | `[117,129]` | `['chen2025grid', 'wpf2026']` | True | triggered |
| q015 | `40000000` | `['agl2025']` | False | 1 grounded citation |
| q023 | `33.33` | `['luccioni2024']` | False | 1 grounded citation |
| q025 | `30` | `['luccioni2025a', 'wu2021b']` | True | triggered |
| q027 | `0` | `['luccioni2024']` | False | 1 grounded citation |
| q029 | `10` | `['talukder2026', 'amazon2023']` | True | triggered |
| q032 | `[10,50]` | `['li2025b']` | False | 1 grounded citation |
| q052 | `2.907` | `['luccioni2024']` | False | 1 grounded citation |
| q056 | `1` | `['mlperfpower2024', 'tokenpowerbench2025']` | True | triggered |
| q061 | `is_blank` | `[]` | False | answer_value is_blank |
| q086 | `0` | `['guidiburden2024', 'gao2025']` | True | triggered |
| q097 | `5600000000` | `['han2024']` | False | 1 grounded citation |
| q104 | `1.33` | `['khan2025']` | False | 1 grounded citation |
| q108 | `74` | `['wu2021a']` | False | 1 grounded citation |
| q112 | `is_blank` | `[]` | False | answer_value is_blank |
| q134 | `[6,7]` | `['vanderbauwhede2024', 'luccioni2025c']` | True | triggered |
| q137 | `14.1` | `['li2025b']` | False | 1 grounded citation |
| q138 | `electricity generation` | `['li2025b', 'morrison2025', 'guidi2026']` | True | triggered |
| q149 | `7.14` | `['luccioni2025c', 'jegham2025']` | True | triggered |
| q150 | `[304,360]` | `['jegham2025', 'li2025b', 'hybridcluster2024', 'patterson2021', 'chen2025grid']` | True | triggered |
| q153 | `15` | `['iea2025']` | False | 1 grounded citation |
| q156 | `1.45` | `['dodge2022', 'patterson2021']` | True | triggered |
| q171 | `100000` | `['agl2025', 'glc2025']` | True | triggered |
| q175 | `0.10` | `['patterson2021']` | False | 1 grounded citation |
| q176 | `transparency and accountability` | `['ebert2024']` | False | 1 grounded citation |
| q183 | `2.907` | `['luccioni2024']` | False | 1 grounded citation |
| q189 | `1.59` | `['patterson2021']` | False | 1 grounded citation |
| q190 | `CodeCarbon` | `['zschache2025', 'morrison2025']` | True | triggered |
| q191 | `Edward J. Markey` | `['ebert2024']` | False | 1 grounded citation |
| q193 | `0.42` | `['jegham2025']` | False | 1 grounded citation |
| q219 | `3` | `['luccioni2025c']` | False | 1 grounded citation |
| q221 | `86.8` | `['luccioni2025c', 'gao2025']` | True | triggered |
| q249 | `178.97` | `['luccioni2024']` | False | 1 grounded citation |
| q252 | `4` | `['gao2025', 'morrison2025']` | True | triggered |
| q264 | `4` | `['wpf2026']` | False | 1 grounded citation |
| q266 | `1.5` | `['wpf2026']` | False | 1 grounded citation |
| q272 | `95` | `['luccioni2023']` | False | 1 grounded citation |
| q293 | `real income effect` | `['luccioni2025a']` | False | 1 grounded citation |
| q324 | `1` | `['wu2021b']` | False | 1 grounded citation |
| q326 | `[1.2,4]` | `['cottier2024']` | False | 1 grounded citation |
| q334 | `1` | `['erben2023']` | False | 1 grounded citation |
| q390 | `6.7` | `['wu2021a']` | False | 1 grounded citation |
| q392 | `1` | `['wu2021b']` | False | 1 grounded citation |
| q410 | `2007` | `['wpf2026']` | False | 1 grounded citation |
| q415 | `75` | `['chen2025grid']` | False | 1 grounded citation |
| q416 | `0.002` | `['luccioni2024']` | False | 1 grounded citation |
| q425 | `John Hennessy` | `['luccioni2025c']` | False | 1 grounded citation |
| q444 | `90` | `['argerich2026']` | False | 1 grounded citation |
| q451 | `node and system` | `['tokenpowerbench2025']` | False | 1 grounded citation |
| q471 | `1.3` | `['amazon2023']` | False | 1 grounded citation |
| q474 | `[29,49]` | `['cottier2024']` | False | 1 grounded citation |
| q499 | `7` | `['zschache2025']` | False | 1 grounded citation |
| q515 | `(15,14.6)` | `['wpf2026']` | False | 1 grounded citation |
| q529 | `1` | `['argerich2026']` | False | 1 grounded citation |
| q541 | `8` | `['shen2024']` | False | 1 grounded citation |
| q555 | `2` | `['samsi2024']` | False | 1 grounded citation |
| q574 | `1` | `['patterson2021']` | False | 1 grounded citation |

## Triggered citation diagnostics

`value points` is the 0.75-weighted contribution. Citation scores are unweighted F1; gain and downside are weighted official-score points per question. Maximum downside respects the nonempty-citation lock; false pruning can sacrifice supported nongold sources, which this gold-based computation does not model. `SUBSET_ONLY` is included in the taxonomy for completeness, although none occurred here.

| QID | Unit | Value correct / points | Grounded P (count) | Gold G (count) | Extras | Missing | Bucket | Current F1 / total | Oracle F1 / Δ total | Max downside | Prior tested |
|---|---|---|---|---|---|---|---|---|---:|---|
| q009 | `household-years` | False / 0.000 | `['chen2025grid', 'wpf2026']` (2) | `['jegham2025', 'patterson2021']` (2) | `['chen2025grid', 'wpf2026']` | `['jegham2025', 'patterson2021']` | DISJOINT | 0.0000 / 0.0500 | 0.0000 / +0.000000 | 0.000000 | Baseline E5 Screen B |
| q025 | `percent` | True / 0.750 | `['luccioni2025a', 'wu2021b']` (2) | `['luccioni2025a']` (1) | `['wu2021b']` | `[]` | SUPERSET_ONLY | 0.6667 / 0.9333 | 1.0000 / +0.066667 | 0.133333 | Baseline E5 Screen B |
| q029 | `multiplier` | False / 0.000 | `['talukder2026', 'amazon2023']` (2) | `['amazon2023', 'li2025b']` (2) | `['talukder2026']` | `['li2025b']` | MIXED_OVERLAP | 0.5000 / 0.1500 | 0.6667 / +0.033333 | 0.100000 | Baseline E5 Screen B |
| q056 | `is_blank` | True / 0.750 | `['mlperfpower2024', 'tokenpowerbench2025']` (2) | `['mlperfpower2024', 'tokenpowerbench2025']` (2) | `[]` | `[]` | EXACT_MATCH | 1.0000 / 1.0000 | 1.0000 / +0.000000 | 0.066667 | not tested in Screen B/preprod |
| q086 | `is_blank` | True / 0.750 | `['guidiburden2024', 'gao2025']` (2) | `['shehabi2024', 'wpf2026']` (2) | `['gao2025', 'guidiburden2024']` | `['shehabi2024', 'wpf2026']` | DISJOINT | 0.0000 / 0.8000 | 0.0000 / +0.000000 | 0.000000 | Baseline E5 Screen B |
| q134 | `multiplier` | True / 0.750 | `['vanderbauwhede2024', 'luccioni2025c']` (2) | `['luccioni2025c', 'vanderbauwhede2024']` (2) | `[]` | `[]` | EXACT_MATCH | 1.0000 / 1.0000 | 1.0000 / +0.000000 | 0.066667 | not tested in Screen B/preprod |
| q138 | `is_blank` | True / 0.750 | `['li2025b', 'morrison2025', 'guidi2026']` (3) | `['bolaoszuiga2026', 'li2025b', 'shehabi2024']` (3) | `['guidi2026', 'morrison2025']` | `['bolaoszuiga2026', 'shehabi2024']` | MIXED_OVERLAP | 0.3333 / 0.8667 | 0.5000 / +0.033333 | 0.066667 | Baseline E5 Screen B |
| q149 | `multiplier` | True / 0.750 | `['luccioni2025c', 'jegham2025']` (2) | `['jegham2025', 'luccioni2025c']` (2) | `[]` | `[]` | EXACT_MATCH | 1.0000 / 1.0000 | 1.0000 / +0.000000 | 0.066667 | not tested in Screen B/preprod |
| q150 | `multiplier` | True / 0.750 | `['jegham2025', 'li2025b', 'hybridcluster2024', 'patterson2021', 'chen2025grid']` (5) | `['jegham2025', 'patterson2021']` (2) | `['chen2025grid', 'hybridcluster2024', 'li2025b']` | `[]` | SUPERSET_ONLY | 0.5714 / 0.9143 | 1.0000 / +0.085714 | 0.114286 | Baseline E5 Screen B |
| q156 | `multiplier` | True / 0.750 | `['dodge2022', 'patterson2021']` (2) | `['patterson2021', 'strubell2019']` (2) | `['dodge2022']` | `['strubell2019']` | MIXED_OVERLAP | 0.5000 / 0.9000 | 0.6667 / +0.033333 | 0.100000 | Baseline E5 Screen B |
| q171 | `gallons per day` | True / 0.750 | `['agl2025', 'glc2025']` (2) | `['agl2025']` (1) | `['glc2025']` | `[]` | SUPERSET_ONLY | 0.6667 / 0.9333 | 1.0000 / +0.066667 | 0.133333 | Baseline E5 Screen B; v2 preprod also tested |
| q190 | `is_blank` | True / 0.750 | `['zschache2025', 'morrison2025']` (2) | `['luccioni2024', 'zschache2025']` (2) | `['morrison2025']` | `['luccioni2024']` | MIXED_OVERLAP | 0.5000 / 0.9000 | 0.6667 / +0.033333 | 0.100000 | Baseline E5 Screen B |
| q221 | `MWh` | True / 0.750 | `['luccioni2025c', 'gao2025']` (2) | `['gao2025', 'luccioni2025c']` (2) | `[]` | `[]` | EXACT_MATCH | 1.0000 / 1.0000 | 1.0000 / +0.000000 | 0.066667 | not tested in Screen B/preprod |
| q252 | `years` | True / 0.750 | `['gao2025', 'morrison2025']` (2) | `['gao2025']` (1) | `['morrison2025']` | `[]` | SUPERSET_ONLY | 0.6667 / 0.9333 | 1.0000 / +0.066667 | 0.133333 | Baseline E5 Screen B |

Already tested on the **same Baseline E5 outputs** in Screen B: `['q009', 'q025', 'q029', 'q086', 'q138', 'q150', 'q156', 'q171', 'q190', 'q252']`. The separate q171 preprod test used a v2 output. Untested baseline cases: `['q056', 'q134', 'q149', 'q221']`. The other Screen B cases not triggered here are excluded from these counts.

## Dry-run packets and cost

All **14 / 14** trigger cases passed the exact `run_layer2_citation_lock` packet construction using an injected mock; all cited source occurrences in the current grounded citation set were present in the compact payload. `0` had a raw-versus-grounded citation-set mismatch. No payload exceeded the earlier 256,000-byte wire guard: `[]`. No claim is made that a model will return a valid proposal or semantic verdict.

The actual q171 preprod payload was 12,591 local tokenizer message-content tokens and 12,621 provider-billed prompt tokens: calibration factor **1.002382654276864426971646414**. It used 2917 completion tokens (including reasoning). The verifier body uses Flash `deepseek/deepseek-v4.1-flash-1017`, `wafer/us`, `max_tokens=4096`, temperature 0 and medium reasoning. Rates from the prior observed route: input $0.036/M and completion $0.50/M; the estimate assumes zero cache hits and applies one-case calibration to local tokenizer counts.

| QID | Payload chars | Wire bytes | Local tokens | Calibrated input | Expected USD | 1.35× input + 4096 output USD |
|---|---:|---:|---:|---:|---:|---:|
| q009 | 20398 | 21265 | 4763 | 4774.35 | $0.001630377 | $0.002280033 |
| q025 | 45431 | 46908 | 11485 | 11512.36 | $0.001872945 | $0.002607501 |
| q029 | 109188 | 113415 | 28068 | 28134.88 | $0.002471356 | $0.003415355 |
| q056 | 62211 | 64299 | 14181 | 14214.79 | $0.001970232 | $0.002738839 |
| q086 | 50185 | 51880 | 12361 | 12390.45 | $0.001904556 | $0.002650176 |
| q134 | 119040 | 122695 | 33094 | 33172.85 | $0.002652723 | $0.003660201 |
| q138 | 26948 | 27985 | 6420 | 6435.30 | $0.001690171 | $0.002360755 |
| q149 | 54615 | 57056 | 16955 | 16995.40 | $0.002070334 | $0.002873976 |
| q150 | 101149 | 104322 | 28975 | 29044.04 | $0.002504085 | $0.003459540 |
| q156 | 48469 | 49690 | 16256 | 16294.73 | $0.002045110 | $0.002839924 |
| q171 | 47496 | 49281 | 12589 | 12619.00 | $0.001912784 | $0.002661283 |
| q190 | 6408 | 6925 | 1602 | 1605.82 | $0.001516309 | $0.002126043 |
| q221 | 29598 | 30813 | 7790 | 7808.56 | $0.001739608 | $0.002427496 |
| q252 | 9643 | 10286 | 2450 | 2455.84 | $0.001546910 | $0.002167354 |

The 1.35× input/full-output calculation is an **upper scenario**, not a proven upper bound: tokenization, framing, route pricing and provider behavior can differ. For future execution, retain the existing **$0.750 cumulative hard cap** (maximum incremental $0.102931843) and perform the reservation check before each sequential call, stopping when it fails. This cap does not guarantee completion. Under the historical route ceiling and 4,096 output tokens, a full-context per-call reservation is **$0.039796736**; guaranteeing all calls at that worst case would need cumulative caps of **$1.204222461** for 14 or **$0.806255101** for the four untested cases. These are calculations, not requested or approved cap increases.

## Integrity

Command: `PYTHONDONTWRITEBYTECODE=1 ../conda_envs/wattbot2026/bin/python experiments/model_probe_v1/inventory_layer2_baseline59.py`. The script disables socket construction and DNS before imports; verifier transport was a local mock, no inference or provider call occurred. Frozen artifacts, real ledgers, prior reports and patched modules were opened read-only; the only new code is this standalone script and the only output files are this report and `inventory.json`. Committed spend remains **$0.647068157**.
