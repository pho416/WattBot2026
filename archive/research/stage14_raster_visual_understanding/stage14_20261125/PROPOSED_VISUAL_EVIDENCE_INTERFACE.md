# Proposed optional visual evidence record

| Group | Fields |
| --- | --- |
| Source identity | `document_id`, `source_pdf_sha256`, one-based `physical_page`, `figure_id` or image xref, `image_sha256`, `bounding_box_pt`, `caption` with PDF provenance |
| Direct visual observations | Observed chart type, visible axis titles, units, scale, ticks and legends, plus chart-relative evidence regions when available |
| Series binding | Stable local series identifiers, visible names, legend swatch or trace color, y-axis identity, and the observation that supports each association |
| Numerical observations | Per-series points with x and y units, exact or approximate status, observed range, method and validation status |
| Derived relations | Formula or comparison, input observation identifiers, shared coordinate range, tolerance and uncertainty |
| Unverified interpretations | Candidate claims, unsupported fields, missing fields and explicit abstention reasons |
| Extraction provenance | Model identifier, revision, prompt and protocol digest, extraction method, configuration and validation protocol |

Source verification checks the PDF digest, image digest, page and bounding box. Each substantive observation carries a separate status such as `unverified`, `verified`, `rejected` or `not_applicable`. Numerical reconstruction carries its own precision and matching tolerance. A downstream ordering statement must name both validated series and the shared plotted interval. Agreement alone supplies a candidate cross-check. Each admitted claim needs source-grounded validation.

Both BD_C2_V and BD_C2_F_V could use the same opt-in adapter after retrieval identifies a candidate document and figure. The adapter would append only verified, citation-ready observations to the existing evidence context with the original PDF and physical page. Unsupported, conflicting, unmatched or missing observations leave the request on the original backbone. Visual rows should be keyed by source identity and extractor revision so a change in PDF, image, model or validation invalidates reuse. This record is a proposal for a subsequent experiment.
