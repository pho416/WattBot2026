# Smallest compatible adapter — specification, not implemented

## Structural gate first

Do not widen `scientific.NUMBER`, strip all alphabetic suffixes, use detector-normalized numbers, or borrow units/captions from adjacent tables. Current evidence is insufficient for deploying a verified parser.

Next controlled experiment: one original-page, generic native geometry adapter that distinguishes **header bands**, **data rows**, and **table-local note regions**. Inputs must be actual detector cell bboxes and original text/glyph spans; no question IDs, source names, gold numeric values, or model-generation substitutions.

Required output schema:

- Document ID, physical page, PDF SHA, table ID/bbox, adapter version and unresolved status.
- Each cell's exact raw text, bbox and span; original numeric substring with Decimal value; separate marker substring/span/font attributes.
- Data row ID and exact row-key cells, including both company and model columns when present; no first-column-only model assertion.
- Column ID and exact multi-line header fragments with individual bboxes/spans; full unit attached only to the same geometric column.
- Caption text and geometry tied to this table only. Another table/caption, intervening prose, or overlapping region makes association unresolved.
- Footnote marker, exact definition, continuation lines, bboxes/spans, linked table/cell IDs, and separate applicability status. Linkage is not semantic entailment. A note broadening lifecycle scope must remain visible to proof policy, not be suppressed.

An attached cell suffix may become numeric only after a unique source-local marker/definition association is demonstrated. `50.5a` is not interchangeable with `50.5kg`, missing-definition `50.5a`, or a marker defined twice. An unresolved footnote, multiple possible headers, merged rows or ambiguous model generations must surface `missing_evidence` / `insufficient_source_fidelity`, not a guessed result.

## Exact future source changes

1. `wattbot/pdf_tables.py::table_packet` / `extract_table_packets`: optional default-OFF adapter using original page geometry; preserve existing extractor when disabled. Do not mutate historical packet IDs or existing receipts. New structured packet IDs must hash their own complete representation.
2. `validate_table_packet`: explicitly validate the new adapter schema/version, all original spans/geometry and table boundaries; do not weaken existing native-packet validation.
3. `scientific.fact_value`: opt-in **cell-only** footnote parser; retain separate raw/numeric/marker records. Bind the selected column header and row-key cells from the verified adapter, never a arbitrary `unit_lines` assertion. Keep Decimal arithmetic unchanged.
4. `operand_verification.source_descriptor`: consume validated multi-column identity and table-local caption/note receipts, preserve explicit ambiguity and lifecycle boundaries. No change to scientific answer/citation serializer.
5. `kohaku_production.py`: only after structural proof, one controlled-experiment flag default False, with A retrieval and existing context budget; no C activation.

These changes are a **future specification**, not edits in ROUND 2E.1. If reliable native header/note association cannot be established generically, compare a targeted installed Docling extractor only with artifacts/dependencies explicitly authorized and already available; source inspection alone cannot certify recovery.

## Required tests before paid evaluation

Two neighboring tables sharing marker names, caption crossing a table boundary, multi-line/merged header, same value in energy/carbon columns, partial/ambiguous note definitions, superscript vs literal unit suffix, identical company with different models, ambiguous generations and model sizes, missing unit, and genuine cross-document comparison. Both Gao operands must pass complete binding on the real page while incompatible Luccioni operands fail; q243/q133 and previously correct tables must not regress. Keep the existing final context limit and record every added byte/token estimate.
