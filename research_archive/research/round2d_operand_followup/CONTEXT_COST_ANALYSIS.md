# Context retention, index work and cost bounds

Source data: [BOUNDED_RETENTION_RESULTS.csv](./BOUNDED_RETENTION_RESULTS.csv),
[FRESH_NATIVE_RETRIEVAL.json](./FRESH_NATIVE_RETRIEVAL.json),
[OFFLINE_RUN_RECEIPT.json](./OFFLINE_RUN_RECEIPT.json).

## q222 controlled comparison

Shared first-proof context has44 deduplicated original packets and112344 prompt
bytes. “Six slots” means the existing **added recovery** budget, not all native
context: native `top_k_final` is unset. Whole-request bound remains512000bytes,
1048576 conservative context tokens,8192 output tokens for every arm.

| Arm | Required doc/passages all | Correct required operands available | New unique packets | Bounded packing bytes | Final prompt bytes | Guarded input-token bound | Required final position |
|---|---|---|---:|---:|---:|---:|---|
| B |0/0|0/2|7|11976|137925|162237|Absent|
| C |0/0|0/2|1|0|125949|149456|Absent|
| A, C OFF |1/1|2/2|6|20551|132895|157231|45; first added slot|
| A+C |1/1|2/2|5|32606|144950|170010|45; first added slot|

B's7 new packets include the existing fact-bound table repair plus6 page
complements; C's1 is that table repair. Old native/table recovery additions are
outside the six **page-complement** slots. Their existing behavior is preserved,
not falsely relabeled as≤6 total native packets. A's triggered branch applies the
same6/32768 budget to the entire newly retrieved addition and does not append the
unrestricted pool. Non-triggered q243/q133 retain existing native/rate recovery;
their total deltas exceed32KB, but are byte-identical to B and their individual
page-complement stage still meets its unchanged bounds.

Fresh q222 raw rank14 is a footnote, not operand-complete evidence. Native parent
expansion yields the table at position40. Reused lexical packing puts its complete
paragraph first among added packets, preserving page21/printed13, original source
hash, header,50.5 lifecycle footnote and Gemma2 group note. No C dependency.

Unrestricted prior append added37 packets/112083bytes. A adds6/20551; its final
prompt is5030bytes smaller than B. This is a conditional context result, **not**
proof of lower actual API cost or higher accuracy.

## Contamination and unresolved scope

Original wrong-model Luccioni packets remain at full-context11/12 in A/A+C.
B/C add another wrong-table packet45. A avoids adding that structured wrong table,
but does not erase or move the old evidence. Full-context semantic prioritization
is therefore **not proven**, even though Gao is first in the added packer.

A's other additions include3 page-label section packets and2 off-scope paragraphs:
Pronk inference/benchmark conclusion/references and Vanderbauwhede ChatGPT
per-query inference calculations. They are below the required table, but not
required training-emission operands. A+C removes page-label slots but fills with
4 off-scope paragraphs, including Haase model-performance/reference material.
Existing C's quantity-alternative heuristic is not a semantic completeness gate.
No evidence supports promoting A+C as an improvement over A.

These are reviewed source-context risks on permitted q222 evidence, not predicted
hidden-test mistakes or observed new LLM answer errors.

## Physical versus replayed work

- **0 paid LLM calls; $0 actual spending.** No actual model input/output usage.
- One fresh native invocation:2 query embeddings/searches, existing CPU Jina
  cache,2.877943724s retrieval/embedding time (cold client/weight load excluded).
- This fresh native result is shared in A/A+C; resumes do not repeat searches.
- Existing q133/q243 and B/C native results are replayed with exact saved query
  plans; no claim of fresh historical initial candidates.
- q222 read-only comparison A performs116 node fetches/3 parent expansions;
  A+C124/7; B322/4; C314/0. Reads include reconstructing saved snippets and native
  parent packing. Saved-pool replay/OS caches confound elapsed-time comparisons.
- No corpus traversal/rebuild or new weights; native index copy437MB is isolated
  scratch, not a new index. Original index/PDF hashes verified unchanged.

Guarded q222 request reservations: B$0.010261006; C$0.009775328;
A$0.010070778; A+C$0.010556380. These are conservative hypothetical reservations,
not billed costs. Token bounds derive from full serialized UTF-8 body+8192;
they are **not** actual DeepSeek tokenizer counts. Actual tokens require a later
authorized inference response.

## Budget review and deferred proposal

[BUDGET_PREFLIGHT.json](./BUDGET_PREFLIGHT.json): canonical research exposure
$0.775000200, working remaining$1.024999800, existing reserve$0.20;1951 completed
entries,0 research reservations/unknown entries. Submission exposure$1.214340114,
remaining working$2.385659886, reserve$0.40;3 uncertain entries ($0.030604684
conservative exposure),1 incomplete and19 rate-limit records preserved. Do not
release, reclassify or transfer those liabilities to authorize research calls.

Historical price caps remain input$0.038/million/output$0.500/million with
zero request fee, original exact model. No fresh route/account credit endpoint
was fetched. These are enforceable configured limits, not a new pricing quote.

The prior **$0.25 total/$0.20 working/$0.05 reserve/≤8 new requests** design remains
deferred, **not an approval request** while overall scope gates HOLD. At the
maximum request bound,8×$0.023863296=$0.190906368 working exposure. No new scope
or reserve created. Any future pilot first needs offline acceptance, new explicit
approval, frozen current-source receipts, canonical/account commitment review and
fresh supported route/credit/pricing preflight. The old12-call pilot is exhausted.
