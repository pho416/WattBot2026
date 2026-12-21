# Automatic P3 v2 — offline execution readiness

**Live dispatcher remains disabled. Zero paid calls this turn.** The prior 8-request and mapping files have not been modified. No Stage 19 work was performed.

## Frozen identities

Archive SHA-256: `9848890f235a7480171b9b644d72128ed911f0c811194b19b471ad0a3481848c`  
Mapping SHA-256: `5616ef08f3be4deec8db3c54c09b490780c48a7d9fe321c86788116facf20a2f`

| Case | Order | Canonical request SHA-256 | Exact serialized wire SHA-256 |
|---|---|---|---|
| q009 | forward | `fee89ccceab684191233158445ab939dc6a787e827747d567519c07c59c71e2d` | `49fcb2be2fdd4c635aa276dbc7582187e8ce42540274bdc310ae61dc7d8226c5` |
| q009 | reverse | `f55d82215f4341509b509e8dfe75d7746740403af37208eba6922d3503b5b3a6` | `a76a520bd0c76dfb350b12b1f50bf8d769bc849b90c536de62eff236d87765ae` |
| q029 | forward | `44368c8e7fb8c19e83e6ff86a67c700b3101d0518821f602bcd0dac840ae3b01` | `970f93f71f88c9bd278114910b73554c3e529f6d52be150512d6a0554dcc8718` |
| q029 | reverse | `8a52000d110f19d232a0782c420d88726d99be0e1207277370f80c92a83761ea` | `503d78c1e192c2b34b13b26b0a564d9db9c6418433424236d5f6bc8b75c62332` |
| q004 | forward | `36944bbb54e92a79da6a0301eb6ebc30fe568380be2b672eb62cb785743bc74c` | `97a7a2b95a88bbef5f273b7d592cd2df203f63c93738c44012eb74b1edbf6f5a` |
| q004 | reverse | `d09adfa8f462d04b507a2da62191c8443122bfa7dedffb7aee572837e433fde0` | `812856d2d0f2c0c1d868a3a696420e79b77ddf27307b726983dc0e667f34941a` |
| q086 | forward | `e96842288a9ccbf38d8b76e2e490c2d5bb67168f4435aa371e76f0bf73403b21` | `8de90e3e1e1c3e4e34fad816bf19cb2729b82b2d1d252c7b6b69cc3302099fc2` |
| q086 | reverse | `5bf8f7a6513bfda441e6fe8ad1f7f051e5b2277f24f07e41167207ece57e39aa` | `3c7c60708e3bc1d1044a1901024bf69d847f59574af2952fa42cbe717132c283` |

## Offline gates

- PASS: reused the validated stability runner’s OpenRouter `/api/v1/chat/completions` urllib transport, serializer, timeout, and key loader. The path is wired through the durable reservation ledger; the explicit `LIVE_DISPATCH_ENABLED=False` and disabled CLI entry point prevent live use. The end-to-end transport path was tested only with a fake URL opener and fake credential.
- PASS: archive and mapping digest checks, eight request hashes, exact frozen sequence, model, 16,384 max output, medium reasoning, no fallback, wafer/us, ceiling, and 256,000-byte wire guard. The read-only endpoint validator is invoked before any future live dispatch and fails closed on missing/incompatible status, routing, rates, or limits. Tests use synthetic endpoint metadata; the provider has not been contacted during this turn.
- PASS: historical ledgers reconcile to $0.110991636 including q057 $0.008842312 once, and are rechecked under lock before every reservation. No previous `AUTO_P3_8Q` response/ledger or remediated execution ledger exists at audit time. This is not proof of a completely unrecorded external request.
- PASS: durable fsync reservation precedes transport; settled provider costs are recorded; uncertain calls retain their reservation and block continuation; duplicates, out-of-order dispatch, budget exceedance, incorrect provider/model/cost, and mutated requests fail closed. Mock tests demonstrate these gates.
- LIMIT: provider-reported `max_tokens` and endpoint price/limits must continue to cover all billed output, including reasoning. Actual present-day provider metadata was not checked in this offline turn; the executable preflight requires a fresh check after authorization. Exact provider tokenization of the changed prompts was not independently measured; wire sizes are 117,080–186,526 bytes. No evidence was truncated.
- LIMIT: passage authentication verifies a match in source-tagged context and extracted source PDF with matching asset hash; it does not prove semantic entailment. The limited unit families and explicit contradiction flags are not a complete unit or fact checker. Unknown relevance/scope is left for P3; positive source-attributed P3 support is a model assertion, not independent verification. These limitations may cause false non-intervention or an unsupported decision.
- LIMIT: final deployment requires new explicit authorization and a deliberate code-level change to the disabled dispatcher. No automatic retry is implemented.

## Budget

- Current reconciled prior including q057: $0.110991636.
- Per-request full-context reservation: $0.045940736 = 1,048,576 × $0.036/M + 16,384 × $0.50/M.
- Empirical eight-call estimate: $0.026417110; plus 10%: $0.0290588210.
- Forecast peak using buffered expected prior settlements plus one conservative reservation: $0.1825943457 against $0.185. This is not a worst-case completion guarantee.
- Sum of eight reservations: $0.367525888; prior plus all eight: $0.478517524. The dispatcher stops before the next call if actual committed spend plus its reservation exceeds the cap.

## CSV exposure reconciliation

The earlier command accidentally displayed a portion of the first train row and the first three test rows. Using prior incident records and ID-only metadata, none of the four affected IDs is in the historically recorded strict-15 set. The metadata does not establish whether these texts had been exposed elsewhere, and accidental access remains an incident. No CSV or protected question content was read for this reconciliation. See `AUTO_P3_CSV_EXPOSURE_RECONCILIATION.json`.

## Focused tests

`pytest -q tests/test_auto_p3_dispatch_readiness.py tests/test_auto_p3_remediation.py -k "not score_only_after_freezing"`: 14 passed, 1 deselected. The scoring test was intentionally not rerun because it rereads the train CSV.

