# Automatic P3 v2 — remediation and independent pre-dispatch review

**Status: BLOCKED, dispatcher disabled; zero paid calls.** This is a 4-question exposed-development preparation, not a generalization result. Existing frozen nine-question protocol and E5 backbone were not overwritten. q057 remains included once in prior committed exposure.

## Option verification

PDF authenticity: SHA-256 of each source PDF matches existing parse manifest; each passage match requires occurrence both in source-tagged CP evidence and normalized text extracted from that PDF. This does not establish semantic entailment. `conditional` means material operands passed these checks and no checked arithmetic or dimensional contradiction was found; replacement still requires consensus with source-attributed positive P3 support. Unknown scope remains resolvable. Unknown arithmetic or dimensions remain unknown, not a proven pass.

| Question | Option | Frozen candidate | Authenticated passages | Value matches | Arithmetic | Unit | Conditional | Reason |
|---|---|---|---:|---:|---|---|---|---|
| q009 | opt_A | E5 | 0/0 | 0/0 | — | — | False | baseline |
| q009 | opt_B | calc_1287MWh_wpf_range | 3/3 | 3/3 | unknown | verified | True | semantic_resolution_pending |
| q009 | opt_C | calc_1287MWh_jegham_avg | 3/3 | 3/3 | unknown | verified | True | semantic_resolution_pending |
| q009 | opt_D | calc_1287MWh_shehabi_avg | 3/3 | 3/3 | unknown | verified | True | semantic_resolution_pending |
| q009 | opt_E | calc_1_29GWh_wpf_range | 3/3 | 3/3 | unknown | verified | True | semantic_resolution_pending |
| q009 | opt_F | calc_1_29GWh_jegham_avg | 3/3 | 3/3 | unknown | verified | True | semantic_resolution_pending |
| q009 | opt_G | calc_anthony_188701kWh_wpf_range | 2/3 | 3/3 | unknown | verified | False | unverified_or_unbound_operand |
| q029 | opt_A | E5 | 0/0 | 0/0 | — | — | False | baseline |
| q029 | opt_B | C3_li2025b_3.14 | 2/2 | 2/2 | verified | verified | True | semantic_resolution_pending |
| q029 | opt_C | C2_li2025b_3.1 | 2/2 | 2/2 | verified | verified | True | semantic_resolution_pending |
| q029 | opt_D | C4_shehabi2024_4.35 | 1/2 | 2/2 | verified | verified | False | unverified_or_unbound_operand |
| q029 | opt_E | C5_shehabi2024_4.52 | 1/2 | 2/2 | verified | verified | False | unverified_or_unbound_operand |
| q029 | opt_F | C1_talukder_1.8 | 2/2 | 2/2 | verified | verified | True | semantic_resolution_pending |
| q004 | opt_A | E5 | 0/0 | 0/0 | — | — | False | baseline |
| q004 | opt_B | calc_meta_llama3_vs_corrected_actual_3_2t | 1/2 | 2/2 | verified | verified | False | unverified_or_unbound_operand |
| q004 | opt_C | calc_meta_llama3_vs_original_284t | 2/2 | 2/2 | verified | verified | True | semantic_resolution_pending |
| q004 | opt_D | calc_gao_llama31_sum_vs_original_284t | 4/4 | 4/4 | verified | verified | True | semantic_resolution_pending |
| q086 | opt_A | E5 | 0/0 | 0/0 | — | — | False | baseline |
| q086 | opt_B | q2_indeterminate_distribution_missing | 3/3 | 0/0 | unknown | unknown | True | semantic_resolution_pending |
| q086 | opt_C | q1_false_wide_power_range | 3/3 | 0/0 | unknown | unknown | True | semantic_resolution_pending |
| q086 | opt_D | q4_false_if_weighted_by_electricity_use | 3/3 | 0/0 | unknown | unknown | True | semantic_resolution_pending |
| q086 | opt_E | q3_partially_true_within_category | 2/2 | 0/0 | unknown | unknown | True | semantic_resolution_pending |

Each B2 ID is kept separate; E5 is a separate baseline because full semantic equivalence is not established. Mappings including exact answers and refs are in `AUTO_P3_REMEDIATED_OPTION_MAPPING.json`. Retaining separateness avoids false merges, but can create redundant options; P3 must preserve E5 if more than one is required or orderings disagree.

q009: candidate passages for the Jegham and WPF interpretations have authenticated, visible operands, so semantic unknown does not preclude resolution. The Anthony path has a non-authenticated passage and is blocked. q029: Li candidates remain conditionally eligible; Shehabi paths contain unverified passages and remain blocked. Therefore false non-intervention remains possible if an authentic relevant quotation cannot be extracted or if P3 cannot disambiguate, particularly the unsupported Shehabi alternatives. No paid recovery has been established.

## Request identity

Eight new bodies are prepared corrections, not exact historical requests; each includes unchanged frozen CP user evidence, corrected answer unit, 16,384 max output, pinned `wafer/us`, disabled fallback, and max prices $0.036/M input and $0.50/M output. SHA-256 below covers the full canonical request and serialized request bytes.

| Question | Order | Canonical SHA-256 | Wire SHA-256 | Bytes |
|---|---|---|---|---:|
| q009 | forward | `fee89ccceab684191233158445ab939dc6a787e827747d567519c07c59c71e2d` | `49fcb2be2fdd4c635aa276dbc7582187e8ce42540274bdc310ae61dc7d8226c5` | 135599 |
| q009 | reverse | `f55d82215f4341509b509e8dfe75d7746740403af37208eba6922d3503b5b3a6` | `a76a520bd0c76dfb350b12b1f50bf8d769bc849b90c536de62eff236d87765ae` | 135599 |
| q029 | forward | `44368c8e7fb8c19e83e6ff86a67c700b3101d0518821f602bcd0dac840ae3b01` | `970f93f71f88c9bd278114910b73554c3e529f6d52be150512d6a0554dcc8718` | 186526 |
| q029 | reverse | `8a52000d110f19d232a0782c420d88726d99be0e1207277370f80c92a83761ea` | `503d78c1e192c2b34b13b26b0a564d9db9c6418433424236d5f6bc8b75c62332` | 186526 |
| q004 | forward | `36944bbb54e92a79da6a0301eb6ebc30fe568380be2b672eb62cb785743bc74c` | `97a7a2b95a88bbef5f273b7d592cd2df203f63c93738c44012eb74b1edbf6f5a` | 136837 |
| q004 | reverse | `d09adfa8f462d04b507a2da62191c8443122bfa7dedffb7aee572837e433fde0` | `812856d2d0f2c0c1d868a3a696420e79b77ddf27307b726983dc0e667f34941a` | 136837 |
| q086 | forward | `e96842288a9ccbf38d8b76e2e490c2d5bb67168f4435aa371e76f0bf73403b21` | `8de90e3e1e1c3e4e34fad816bf19cb2729b82b2d1d252c7b6b69cc3302099fc2` | 117080 |
| q086 | reverse | `5bf8f7a6513bfda441e6fe8ad1f7f051e5b2277f24f07e41167207ece57e39aa` | `3c7c60708e3bc1d1044a1901024bf69d847f59574af2952fa42cbe717132c283` | 117080 |

## Budget

Prior committed including q057: $0.110991636. Per-request conservative reservation: $0.045940736. Estimated eight-call expenditure: $0.026417110; with 10% buffer: $0.0290588210. Estimated sequential peak: $0.1825943457 against $0.185. Sum of eight conditional reservations: $0.367525888; prior plus all eight: $0.478517524. The peak uses buffered expected settlement of previous requests, so it does not guarantee completion under worst-case costs. A live dispatcher must enforce actual spend and unresolved liabilities each time.

## Gates and limitations

- PASS: source asset hashes, passage checks, no cross-candidate merging, scoped evidence preservation, 8 regenerated bodies and SHA identities, routing fields, output limit, wire guard, official scorer regression tests, gold-after-decision boundary, mocked reserve/settle/no-retry and uncertain-liability behavior (see focused pytest results).
- PARTIAL/BLOCKER: the new ledger engine is mock-only; no repaired live transport is wired or independently validated. Both entry points remain disabled. The mock ledger uses the supplied prior total rather than independently reconciling every historical component at execution time.
- PARTIAL/BLOCKER: no semantic entailment verifier is claimed; P3 source citation and rationale are asserted model output, not independent proof. Dimensional checks recognize only a small family set; explicit factual contradictions and more complex unit incompatibilities are not exhaustively detected. Some q009 arithmetic expressions remain unsupported by the existing checker. These are unresolved integrity limitations, not verified safety guarantees.
- Price and endpoint limits come from the prior read-only preflight snapshot, not a fresh authenticated provider check. No paid call has been made.
- q004 historical regression remains unwaived. The four accepted CP displacement exceptions remain unchanged.

## Accidental exposure incident

While checking the CSV header encoding, a `head -c 500` command also printed the first train row and portions of the first three `test_Q.csv` rows (IDs q001, q002, q005, q006). Their protection/exposure status was not established. These texts were not used in option construction, mapping, tests, or evaluation. This was an unintended data access and should be treated as a potential exposure until reconciled using identifiers and exposure metadata without inspecting their content.
