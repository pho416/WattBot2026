# Jina v3 candidate-discrimination feasibility

Jina text-matching ranked the paraphrase first on 8/18 synthetic hard-negative pairs (44.4%); 10 errors, 0 ties, mean positive-minus-negative margin -0.0057. Token-count cosine ranked the paraphrase first on 2/18 (11.1%); 15 errors, 1 ties, mean margin -0.2570. Ties use tolerance 1e-6. Three ambiguous examples are unscored.

| Category | Jina correct / 2 | Lexical correct / 2 | Jina mean margin |
|---|---:|---:|---:|
| causality | 1/2 | 1/2 | +0.0678 |
| entity | 2/2 | 0/2 | +0.0502 |
| numerical meaning | 0/2 | 0/2 | -0.1282 |
| operand order | 0/2 | 0/2 | -0.0860 |
| reported vs derived | 0/2 | 0/2 | -0.0388 |
| scope | 2/2 | 0/2 | +0.0657 |
| statistical quantity | 1/2 | 1/2 | -0.0036 |
| time | 1/2 | 0/2 | +0.0015 |
| units | 1/2 | 0/2 | +0.0205 |

| Pair | Jina positive cosine | Jina negative cosine | Margin | Jina result | Lexical result |
|---|---:|---:|---:|---|---|
| scope_1 | 0.9766 | 0.8978 | +0.0788 | positive | negative |
| scope_2 | 0.9744 | 0.9219 | +0.0525 | positive | negative |
| stat_1 | 0.9459 | 0.9663 | -0.0203 | negative | negative |
| stat_2 | 0.9964 | 0.9833 | +0.0131 | positive | positive |
| entity_1 | 0.9638 | 0.9203 | +0.0436 | positive | negative |
| entity_2 | 0.9820 | 0.9252 | +0.0568 | positive | negative |
| time_1 | 0.9225 | 0.9249 | -0.0024 | negative | negative |
| time_2 | 0.9901 | 0.9847 | +0.0055 | positive | negative |
| unit_1 | 0.9641 | 0.8960 | +0.0682 | positive | tie |
| unit_2 | 0.9632 | 0.9903 | -0.0271 | negative | negative |
| num_1 | 0.7177 | 0.9628 | -0.2452 | negative | negative |
| num_2 | 0.9716 | 0.9829 | -0.0113 | negative | negative |
| order_1 | 0.8402 | 0.9748 | -0.1346 | negative | negative |
| order_2 | 0.9605 | 0.9977 | -0.0373 | negative | negative |
| reported_1 | 0.9044 | 0.9151 | -0.0107 | negative | negative |
| reported_2 | 0.9160 | 0.9829 | -0.0670 | negative | negative |
| causal_1 | 0.8841 | 0.9649 | -0.0808 | negative | negative |
| causal_2 | 0.9290 | 0.7127 | +0.2164 | positive | positive |

## Ambiguous probes (not scored)

| Probe | Candidate A cosine | Candidate B cosine | Difference A−B | Why neither is established |
|---|---:|---:|---:|---|
| amb_1 | 0.9591 | 0.9009 | +0.0582 | The anchor does not specify the scope; neither candidate is established. |
| amb_2 | 0.8985 | 0.8972 | +0.0013 | The anchor does not identify the statistical quantity. |
| amb_3 | 0.8933 | 0.8864 | +0.0069 | Co-movement alone establishes neither causal direction. |

## Interpretation

Each category has two hand-authored pairs. Negatives are intentionally close surface edits while positives often change wording; results are a stress test, not a benchmark estimate. The baseline is case-folded bag-of-words token-count cosine and ignores word order. Similarity is not entailment. Do not use this score alone as a candidate selector or as proof of numerical or causal correctness. The results do not justify a Reverse QA study whose decision rule relies on this similarity score to establish correctness. A different source-grounded Reverse QA formulation is not tested and remains unproven.

The frozen dataset is `repro/jina_feasibility/pairs.json`, runner `repro/jina_feasibility/run_offline.py`, and per-case results `JINA_FEASIBILITY_RESULTS.json`. Local snapshot revision `ab036b023d30b4d1138c4c3bfa9f0c445ab455d6` used its verified weight SHA-256, CPU, 1024-dimensional normalized embeddings and the text-matching adapter. The existing environment emitted a tokenizer regex warning; tokenizer behavior was not changed. Focused tests passed. No paid calls, CP changes, selector, LLM answers or reserved questions.
