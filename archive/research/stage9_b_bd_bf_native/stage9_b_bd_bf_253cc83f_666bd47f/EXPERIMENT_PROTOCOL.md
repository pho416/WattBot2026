# Stage 9 B / BD / BF native comparison ? frozen protocol

Run: `stage9_b_bd_bf_253cc83f_666bd47f`  
Status: `COMPLETED_AND_SCORED`  
Protocol SHA-256: `e516bd70dd37b2b217c5df32931dea0485f798d501cc89fb936e0d8c8d119777`  
Cohort manifest SHA-256: `0ef16cae218ce7cf3f59dce806ad2e284e53a244cbdb443bfa2c42fd8e8a00b1`

## Arms and invariants

- **B:** current Stage 9 candidate, canonical dense retrieval.
- **BD:** B plus the frozen Stage 8F D_P bounded BM25 and authenticated source completion.
- **BF:** BD plus the existing source-verified table adapter.

All arms used the Stage 9 prompt/serializer, DeepSeek `deepseek/deepseek-v4.1-flash-1017` through OpenRouter/Wafer, temperature 0, 4096 max output tokens, the same source/index and scorer. Proof head, E/G selection, retries and provider fallback were off. Candidate and canonical index were unchanged.

## Frozen questions

q435, q257, q360, q241, q073, q159, q519, q212, q296, q232 (n=10). The cohort was drawn by deterministic seeded ranking from the frozen parent 24-question set; the budgeted selection and quotas are in `FRESH_COHORT_MANIFEST.json`. Labels were not accessed during selection or generation. Prediction freeze preceded scoring.

## Important actual-request equivalence

For all 10 questions, the final BF request SHA-256 equals BD's. BF therefore reused BD's authenticated response; it did not produce an independent generation. The arm comparison measures no incremental table request or answer effect on this cohort.

## Reproduction (offline artifact validation only)

From the repository root in PowerShell:

```powershell
$run = 'outputs/research/stage9_b_bd_bf_native/stage9_b_bd_bf_253cc83f_666bd47f'
.\.step5-local-env\Scripts\python.exe -c "import hashlib,json,pathlib; p=pathlib.Path('$run'); r=json.loads((p/'RUN_RECEIPT.json').read_text()); assert hashlib.sha256((p/'RAW_PREDICTIONS.jsonl').read_bytes()).hexdigest()==r['raw_predictions_sha256']; print(r['status'], r['run_id'])"
```

This validates archived artifacts; it does not dispatch requests or rerun scoring.
