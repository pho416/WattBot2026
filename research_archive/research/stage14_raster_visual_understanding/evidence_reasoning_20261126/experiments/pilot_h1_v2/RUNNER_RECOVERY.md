# Pilot runner recovery note

The first A1-E0 text-reasoner launch loaded the same model and settings as A1-S but failed all eight requests before `generate()`: the A1-S JSONL adapter accepted `evidence_json` as a JSON string, while the A1-E0 runner supplied the already parsed JSON object. Those failures are preserved in `A1-E0_reasoned.jsonl` as the first eight rows. No answer generation occurred for those rows.

The adapter now accepts either a string or object, validates that the result is an object, and skips only QIDs with an `ok` result. Recovery outputs append to the same JSONL. For scoring, use the latest successful row per QID and retain the original failed rows in the execution audit. The A1-S records are unaffected because their input representation was a string.
