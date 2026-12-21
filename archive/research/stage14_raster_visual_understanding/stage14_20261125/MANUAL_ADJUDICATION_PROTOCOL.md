# Source-grounded qualitative checks

Use the frozen identity and original image for each row. Use the frozen Stage 13 relations as references. Assign each applicable claim one of `supported`, `missing`, `contradicted` or `unverified`. Distinguish directly emitted relations from claims derived from correctly bound numerical outputs. If a model leaves a claim out, its independent answer receives missing coverage for that claim. A numeral with no annotated correspondence remains unverified until the image is inspected.

| Figure | Evidence to check |
| --- | --- |
| q511 | Blue Transformer and dark-red Evolved Transformer, both upward, Evolved above throughout overlap, no crossing, confidence bands and arrows excluded as series |
| P01 | Logarithmic x-axis, both series rise, blue greater from 100 onward |
| P02 | Flat FedSmall and increasing other series, Federated FlexTrain below FedSmall at 0.05 and above by 0.2 |
| P03 | Both printed series, GPT-3 is the sole order reversal, 330 W and 300 W bound to the correct series |
| P05 | Peak in 2020, lowest in 2019, separate MGD and MLD scales |
| P06 | Industry Average binds to right axis, trends decrease for Google and Industry Average, Facebook remains approximately flat |
| P07 | All four model means sit within a narrow range, error bars are not independent values |
| P08 | Peak plateau occurs roughly 7–23 s, annotate red arrows or guides separately from measured power |
| P09 | Record span differences between traces and rank final values by epsilon, without extrapolating to common x |
| P10 | A100 exceeds V100 at the three labelled model sizes and the y scale is logarithmic |

Use N01–N07 to check evidence leakage and rejection. Some unsupported-chart numbers can be true transcriptions. They still fail the target extraction scope when emitted as supported Cartesian evidence. Distinguish hallucinated values from genuine content on unsupported figures. No inference prompt receives these checks, captions or expected values.
