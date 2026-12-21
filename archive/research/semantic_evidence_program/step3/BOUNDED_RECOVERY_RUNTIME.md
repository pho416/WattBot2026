# Step 03 bounded recovery runtime

## Hierarchy accounting correction

Index-triggered hierarchy expansion now increments the same round and cumulative counter as local hierarchy recovery, including completed work on failed batches. A successful returned batch exceeding the shared hierarchy lookup budget is rejected before merge with a technical budget failure and no further recovery. This is a returned-batch acceptance and continuation limit; it cannot preempt already-completed adapter reads. See [HIERARCHY_ACCOUNTING_CORRECTION.md](./HIERARCHY_ACCOUNTING_CORRECTION.md) for six passing regression cases and full results. No semantic rule or historical source receipt changed.

`EvidenceGapRecoveryController.run` implements bounded local/index retrieval, source validation, merge, and Step 2 reassessment. The typed report is `EvidenceGapRecoveryReport`; every round retains decisions, queries, operation counts, returned/new/rejected nodes, provenance, separate progress metrics, coverage after reassessment, elapsed time, and stop reason.

## Enforced limits

| Resource | Bound |
| --- | ---: |
| Recovery rounds | 2 |
| Unique index queries per round | 2 |
| Total index queries | 4 |
| Dense/BM25 retrieval operations | 4 maximum; BM25 is disabled, each dense `store.search` is counted |
| Upstream `top_k` | 6 per targeted query |
| Additional unique nodes | 24 |
| Additional evidence text | 48,000 characters |
| Total packets / total text | 256 / 240,000 characters, also enforced by Step 2 |
| Local page lookups / hierarchy nodes | 2 / 24 |
| Adapter deadline | 60 seconds |
| Serialized report | 512,000 bytes; over-bound reports are not truncated |

The canonical adapter rejects an unexpected BM25 search or retrieval fan-out that differs from issued query count. It records operation-count completeness separately for callbacks that fail before they can report actual fan-out. Local page and hierarchy calls are counted separately from index operations. `Corpus.recover_tables` uses the already-loaded PDF corpus; Step 3 calls it with `geometry_adapter=True` to preserve table rows, headers, cells, spans, and source hash.

## Stop and progress rules

The runtime stops on no eligible gap, semantic-pending-only evidence, contradiction, technical failure, timeout, invalid provenance, budget exhaustion, repeated query/cycle, no new nodes, no coverage progress, or exhausted round/query limits. Returning more nodes is not progress by itself.

`CoverageProgress` separates:

- **Source coverage:** new validated anchors or missing links filled for a requirement.
- **Semantic resolution:** a requirement changes to a source-supported or contradicted state under the existing Step 2 assessor.

A new candidate anchor may improve source availability while semantic status remains pending. Step 3 never relaxes Step 2's relation entailment rules. The semantic model remains unavailable, so the fixture bridge is verified only because the existing narrow explicit textual relation rule recognizes the source sentence.

Original packets are retained in input order. New packets are appended in deterministic result order and carry round/query provenance. Duplicate node IDs are accepted only when document/page/hash/text are identical; distinct node IDs with identical text remain distinct. Invalid source identity or corrupt duplicate identity is a technical failure. Packet/character caps reject the whole over-budget batch rather than silently truncating source text.

Fixture metrics are local integration checks, not corpus-level recall/accuracy estimates. The synthetic bridge fixture uses one query, one dense operation, one new node, no provider request, and one newly supported directed bridge. Real pinned-index progress remains pending.
