# Research cleanup — 2026-11-26

## What changed

Removed the disposable copied Jina model cache from
`strong_native_kohaku/run_20261120T100507Z_a96987b5de/runtime3_cache/`.
Its `model.safetensors` SHA-256 matched the persistent active Hub blob
`data/phase2/models/hub/models--jinaai--jina-embeddings-v3/blobs/17ca06efd886a065d0081912b04c9e27ef5086a9dd09659cce32aa9c84587f23`
exactly: `17ca06efd886a065d0081912b04c9e27ef5086a9dd09659cce32aa9c84587f23`.
The corresponding model metadata and all paid-run deliverables (predictions,
requests/responses, actual-cost ledger, official score comparison, provenance,
and decision) were retained. The persistent model cache remains the active copy.

The full `outputs/research` logical directory size changed from 3,334,826,043
bytes to 2,171,461,014 bytes, a decrease of **1,163,365,029 bytes** (about
1.08 GiB). These are `du -sb` logical directory-byte measurements, not a
quota-service allocation receipt. The account quota service still returns
`Connection refused`; filesystem free space is not a measure of this account's
quota.

## Retained essentials

- Canonical baseline and active Kohaku index: `backbone_duel_20261114/`,
  including `kohaku_index/native.db` and the distinct pre-resume database
  snapshot.
- All API budget and reservation records: `backbone_api_budget/` and retained
  paid-run ledgers.
- Native comparison frozen manifests, requests, predictions, responses, and
  official score outputs: `native20_eval/`.
- Significant retrieval, C2, vector geometry, table extraction, and visual
  understanding findings linked by `RESEARCH_SUMMARY.md`.
- Current Structural-First GAVE outputs and code; independent frozen evaluation
  and holdout records.
- Paid `strong_native_kohaku` experiment deliverables; only its redundant
  checkpoint copy was removed.

No corpus files, unrelated projects, API ledgers, or unique paid request and
response records were removed in this cleanup.

## Qwen migration status

The source Qwen checkpoint is present in scratch at
`/tmp/wattbot-stage14.VJejE4/models/R1/c202236235762e1c871ad0ccb60c8ee5ba337b9a`
and measures 19,329,318,544 bytes. A previous authorized migration attempt
failed with quota exhaustion after copying approximately 5.5 GiB. This cleanup
reclaimed about 1.08 GiB logically, far below the remaining checkpoint size.
The NFS quota service is unavailable, so destination quota cannot be verified.
No second copy was started without sufficient verified capacity; the existing
isolated inference environments remain unchanged.

## Intentionally retained pending more capacity or explicit deletion scope

`backbone_duel_20261114/kohaku_index/native.pre_resume.backup.db` is a unique
448,364,544-byte SQLite snapshot. It is not byte-identical to the active index,
so it was retained. Automatic review rejected deleting this unique snapshot as
potential loss of index/research evidence. No workaround was attempted.
