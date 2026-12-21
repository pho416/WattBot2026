# Step 03 semantic recovery correctness

## Three independent questions

For each requirement, the controller distinguishes:

1. **Source availability:** are the exact required entity, bridge, unit, table header/cell, or scope anchors in retained source packets?
2. **Semantic interpretation:** do those exact passages support the directed relationship under Step 2's current assessor?
3. **Processing health:** did extraction, source validation, serialization, and retrieval complete successfully?

Only a concrete missing source role can generate retrieval. A relevant passage already present with an unresolved relation remains `SEMANTIC_INTERPRETATION_PENDING`. An invalid source anchor, timeout, unavailable retrieval adapter, or failed extraction is `TECHNICAL_FAILURE`; it cannot be relabeled as insufficient evidence or routed into repeated retrieval. Contradictions are retained and never searched away.

## Falsifiable positive and negative cases

- **Injected bridge positive:** initial evidence supports `Model A -> parameter count`, but the benchmark bridge is absent. The controller generates the typed directed query, the injected deterministic retriever returns `Benchmark X evaluates Model A.`, and the original Step 2 assembler supports that edge with its exact quote, source ID, page, and hash. The dependent chain becomes `VERIFIED_GROUNDED_DERIVATION`. Source and semantic progress are separately recorded in [deterministic_bridge_fixture.json](./test_receipts/deterministic_bridge_fixture.json). This is not a pinned-index retrieval receipt.
- **Wrong benchmark negative:** `Benchmark Y evaluates Model A.` does not support the requested Benchmark X edge; the chain remains unresolved, semantic progress is zero, and the normalized query cycle stops another search.
- **Present-but-unclear negative:** a complete passage containing both exact endpoints with an unreviewed predicate produces zero automatic retrieval calls.
- **Mixed requirements:** a distinct missing bridge is retrieved while another relation in already retained text remains `CANDIDATE / MODEL_UNAVAILABLE`. The search does not promote that second relation.
- **q243:** the saved Step 2 artifact has 54 native packets and `SEMANTIC_INTERPRETATION_PENDING`; analyzed-model identity remains an alias candidate. The gate fixture issues zero index/page searches. It does not claim new q243 retrieval or live answer accuracy.
- **Page context positive/negative:** actual q222 page geometry restores a faithful table source anchor; test controls reject a wrong page and wrong header, and a retained faithful grid causes zero page reads.
- **Technical controls:** extraction, invalid anchor, timeout, serialization/truncation, invalid requirements, and failed retrieval block new recovery calls and retain the original evidence set.

## Limits on the claim

There is no authorized semantic model call in Step 3 and no suitable local semantic model runtime was established in Step 1. Explicit source assertions use Step 2's narrow deterministic evaluator. Paraphrase and ambiguous relation inference remain pending. The new 28-case Step 3 test module and full regression suite are controlled software tests, not estimates of unseen-question accuracy, false-support rate, or retrieval recall. The saved q243 receipt and deterministic bridge fixture do not demonstrate a fresh model answer.
