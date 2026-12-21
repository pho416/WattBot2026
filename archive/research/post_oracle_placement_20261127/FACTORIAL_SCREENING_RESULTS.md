# Factorial screening results

All 22 authorized requests completed; spend $0.022551516; maximum measured prior committed spend plus next reservation $0.027686784; cap $0.05. All 22 pre-dispatch checks used exact decimal amounts. No retries or unresolved entries. Historical exact-SHA responses were reused.

Cells: B = frozen backbone, P = placement, C = child descent, CP = combined. Entries below are per-question changes in official weighted score. Interaction = CP − C − P + B. Equal request bodies share responses; those zero contrasts carry no new independent experiment.

| Question | B | P | C | CP | P−B | CP−C | C−B | CP−P | Interaction |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| q004 | 0.2500 | 1.0000 | 0.2500 | 1.0000 | +0.7500 | +0.7500 | +0.0000 | +0.0000 | +0.0000 |
| q029 | 0.1167 | 0.1167 | 0.1167 | 0.1167 | +0.0000 | +0.0000 | +0.0000 | +0.0000 | +0.0000 |
| q176 | 0.0500 | 0.0500 | 0.2500 | 1.0000 | +0.0000 | +0.7500 | +0.2000 | +0.9500 | +0.7500 |
| q189 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | +0.0000 | +0.0000 | +0.0000 | +0.0000 | +0.0000 |
| q252 | 0.0500 | 0.0500 | 0.9000 | 0.9000 | +0.0000 | +0.0000 | +0.8500 | +0.8500 | +0.0000 |
| q061 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | +0.0000 | +0.0000 | +0.0000 | +0.0000 | +0.0000 |
| q190 | 0.8667 | 0.8667 | 0.8667 | 0.8667 | +0.0000 | +0.0000 | +0.0000 | +0.0000 | +0.0000 |
| q221 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | +0.0000 | +0.0000 | +0.0000 | +0.0000 | +0.0000 |
| q471 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | +0.0000 | +0.0000 | +0.0000 | +0.0000 | +0.0000 |
| q008 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | +0.0000 | +0.0000 | +0.0000 | +0.0000 | +0.0000 |
| q097 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | +0.0000 | +0.0000 | +0.0000 | +0.0000 | +0.0000 |

For q176, P=B. Child descent changes the score from 0.0500 to 0.2500: its raw answer value contains the reference phrase plus extra content, which the official exact-value check rejects; citation credit increases. CP scores 1.0000 with the exact value. The observed +0.7500 placement contrast within child descent and +0.7500 interaction use different generations and historical reuse, so they do not establish a causal generalization.

Exact q176 CP raw response:

```json
{
  "explanation": "The context states that limited availability of energy-reporting data reduces transparency and accountability, thereby weakening public oversight and market responses. The answer_unit is \"is_blank\", so no measurement unit applies; the answer is a categorical description rather than a numeric value.",
  "answer": "Limited availability of energy-reporting data weakens transparency and accountability, and the potential for public oversight and market responses.",
  "answer_value": "transparency and accountability",
  "ref_id": ["ebert2024"]
}
```

The four successful textual controls q061, q190, q221, q471 and two successful raster controls q008, q097 retain their original answer correctness and weighted scores in all four cells. q190 retains its original partial citation score (0.5 F1); no change is hidden by describing its answer as successful. q004 produced 40 under P/CP (B/C: 40.1), but remains unresolved and is not waived. q029 remains unchanged. Child descent corrected the q252 answer under both placements.

These are selected exposed development cases with single responses, not an independent validation or variance-controlled causal estimate. S, B operand organization and numerical canonicalization remain on HOLD. No promotion, additional architecture change, zero-touch exposure or Stage 19. The JSON results retain every raw q176 response, complete hashes and cell-level details.
