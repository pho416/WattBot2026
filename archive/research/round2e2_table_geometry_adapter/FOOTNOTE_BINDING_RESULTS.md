# Footnote binding — PASS

The original emissions cell is `50.5a ` (trailing source space preserved). It is never rewritten to an unmarked cell.

| Component | Source receipt |
| --- | --- |
| Raw cell | Row 0, column 5, company BigScience, model BLOOM |
| Numeric component | `50.5`; 9-point original span; bbox `[447.1799927,169.7459869,463.1495667,181.7879791]` |
| Marker | `a`; separate 6-point span, superscript flag 1, raised baseline y=175.9799805 versus numeric y=178.9799805 |
| Definition | `aThis amount accounts for all processes ranging from equipment manufacturing to energy-based operational consumption. ` |
| Definition bbox | `[90.0,316.8925171,491.2164307,327.5697327]` |
| Provenance | Same pinned document, physical page 21, exact table-local note region below the bottom rule |

The serialized numeric substring is `[354,358)` and marker substring `[358,359)`. The definition is a unique `a` in this exact table's contiguous note block. Original marker/definition font attributes, PDF bboxes and packet offsets are retained in [FOOTNOTE_BINDING.json](./FOOTNOTE_BINDING.json). The carbon header/unit and both row keys are established independently of the marker.

The definition broadens the reported quantity to lifecycle processes. It remains visible in the source-bound operand assessment. The unchanged q222 asks for **reported** training emissions; the source table explicitly labels these reported values as training emissions, and the note does not exclude that reported comparison. The verifier does not relabel the number as exclusively operational or exclusively training-only emissions. A separate generic exclusive-scope test rejects that narrower assertion, and an attached note explicitly excluding the requested metric also rejects the operand. This is deterministic source-constraint verification, not universal semantic entailment.

Generic tests reject missing definitions, duplicate definitions, markers defined only under a neighboring table, unsupported alphabetic/unit suffixes, model tokens, citation suffixes and unresolved numeric geometry. Scientific notation remains intact, including marked `5.3e1a` only when the PDF separately contains numeric `5.3e1` and a verified superscript `a`. No global suffix stripping occurs. The generic number parser remains unchanged.
