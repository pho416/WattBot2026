# Final Stage 10A mechanism decision

**Decision: `KEEP_STAGE10A`**

## Evidence comparison

- C0 was reconstructed from the campaign’s archived physical BD request bodies, preserving their exact model, temperature, provider, answer contract and prompt. Builder wire-request hashes and byte lengths matched the authenticated 24/24 campaign ledger entries. The real native prompt renderer and Stage 8D `fit_snippets` packer also replayed all 24 prompts.
- N and K80/K100/K120 were run on all 24 frozen planner outputs. Each began with the complete frozen BD context, used the actual `bounded_dense_preserving_union` selector, the actual Stage 8D whole-snippet packer, the archived physical request configuration and the 256,000-byte hard guard. Supplemental capacity was 10,000 bytes for a matched comparison with C2. All original unique C0 evidence was retained (24/24 each); no original node was displaced.
- N/K candidate evidence did not become answer-bearing final prompt evidence for q516 or q482. Candidate inspection shows that some evidence-bearing source text was available in their intermediate pools, but the unchanged selector omitted it. C2 appended the authenticated source spans for both, within 1,122 bytes (q516) and 1,276 bytes (q482). The refreshed C2 build matches the current Stage 10A hashes and selected spans for all 24.
- Among the four independently reviewed diagnostics, the 2/2 retrieval-addressable evidence-loss cases q516/q482 are complete only under C2. q565 remains a figure-geometry failure. q220 remains an evidence-complete reasoning/proof-policy control. The other 20 requirements remain `UNKNOWN`; no all-24 CompleteEvidenceRate is claimed.

## q516 and q482 outcomes

| Case | C0 | N | K80 | K100 | K120 | C2 |
|---|---|---|---|---|---|---|
| q516 result vs largest-model baseline | Missing | Missing; target sentence not in neighbor pool | Candidate text available, but not serialized | Candidate text available, but not serialized | Candidate text available, but not serialized | Recovered verbatim from GreenServ p.8, box15 |
| q482 GPU operands and scope | 30,000 GPU-hours only | Page-6 candidate text available but not serialized | Candidate text available but not serialized | Candidate text available but not serialized | Candidate text available but not serialized | Recovered verbatim from Shen p.6, box3 |

K demonstrates why candidate availability is not evidence exposure: added BM25 depth reaches source-bearing GreenServ/Shen text in the intermediate pool, while the unchanged lexical selector chooses other spans. N expands immediate neighbors of actual candidates; it can discover a Shen p.6 scope span for q482, yet that span still does not survive selection. C2 is the only tested policy that closes both verified prompt losses at the same 10 KB supplemental cap. q565 geometry is not recoverable from textual neighbors, higher textual top-K, or C2. q220 is not an evidence-retrieval win.

## Cost, provenance, and regressions

All five control arms cover 24 questions each. Every new node candidate was source-authenticated; baseline prompts are hash-pinned to physical request artifacts. Original C0 node evidence was retained for every N/K request; no baseline source node was displaced. Exact request sizes, duplicate counts, per-question construction latency, retrieval workload, process CPU and sampled peak memory are in `LATENCY_AND_CONTEXT_COST.csv`. The replay made 0 provider calls. The N/K replay took 204.85 seconds total, used 191.28 CPU seconds, sampled 900.9 MB peak RSS, and ran 288 BM25 query calls across top-k 16/80/100/120. C2’s current regenerated growth totals 2398 bytes; local token counts remain unknown.

The frozen candidate pools were replayed again through selector, packer and serializer: **120/120** request builds reproduced byte hashes and evidence node lists. Focused replay, provenance, regression and Stage 10A tests are listed in `COMPLETION_RECEIPT.json`.

## Decision limits

This is evidence propagation, not answer evaluation. It does not measure Answer Accuracy, Official Score, citation quality, or hidden-test generalization. The 24 exposed questions cannot be reused for a fresh accuracy test. The full training-ID scan found no currently untouched development questions. A future paired native test needs a newly designated untouched cohort, independent annotations, valid token accounting, and new campaign authorization. No paid inference was run.

The four historical C2 hash differences are output-snapshot drift: old rows appended spans for q244/q286/q478/q568; the current authoritative rerun selects none, so each current recovered request equals its unchanged baseline hash. The original parallel-audit receipt records that C2 outputs changed during that audit and that the pinned old output hashes do not match the live/current ones. The exact historical cause of candidate eligibility changing is not recoverable because the old snapshot has no immutable builder/input receipt; the old rows are preserved and excluded.
