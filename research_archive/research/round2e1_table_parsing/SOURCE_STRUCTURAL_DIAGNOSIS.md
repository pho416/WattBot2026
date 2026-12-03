# Verified source-level diagnosis

## What was inspected

- `wattbot/parsing.py::parse_corpus` / `structure_document`: existing PDF text/layout parsing and nearby caption attachment. Not invoked; no corpus parsing or reindexing occurred.
- `wattbot/corpus.py::table_rows`: markdown grid parsing with original row offsets, explicitly `faithful_cell_grid=False`; flat native paragraphs without pipe-delimited rows do not become verified table grids.
- `Corpus.recover_tables` → `pdf_tables.extract_table_packets` → `table_packet`: one-page hash-authenticated native detector and original `Page.get_textbox` cells.
- `scientific.fact_value`: explicit cell source spans, header and row-label integrity checks, original numeric token check, bound unit check and Decimal conversion.
- `pdf_tables.row_label_columns` and `validate_table_packet`: first/repeated header-group identity and immutable native packet validation.
- `operand_verification.source_descriptor` / `verify_operand_bindings`: cell-level identity/metric/scope constraints; they cannot reconstruct missing headers/notes or infer alternate model columns.

## Actual Gao page 21, printed page 13

Source SHA-256: `b9f2d340332db8ad0dcfb12ba3b3605a8801800c06df9dde51123e261bdbd2d8`.

The installed native detector returns one 9-row, 6-column matrix. Its external header bbox extends from y=110.3159 to y=134.4027, overlapping the caption continuation. The recorded table bbox is approximately `[95.4000, 134.4027, 518.2110, 268.5996]`. The true header text spans three lines; the first three detector body rows contain those fragments rather than data records.

Actual extracted header cells include `able 1: Repo\nmodels\nDeveloping`, `orted energy con\nModel`, and `cted generative AI\nMetric tons`. This is confirmed caption/header mixing, not merely a hypothetical adjacent-table risk. The full carbon unit appears in a later body/header-fragment row, not the selected column header.

Original textbox data cells retain:

| Native body index (0-based) | Company column 0 | Model column 1 | Energy column 4 | Carbon column 5 |
| --- | --- | --- | --- | --- |
| 3 | BigScience | BLOOM | 433.2 | 50.5a |
| 4 | Google | Gemma2 | Not availableb | 1,247.61 |

These physical body-cell coordinates and exact raw strings are available. **Their complete scientific bindings are not verified**. `row_label_columns` only identifies column 0 in this packet: company is not model. A generic adapter must retain both identities rather than silently relabel BigScience as BLOOM or Google as Gemma2.

The detector's own text gives `505a\n.` and `124761\n, .`. WattBot correctly preserves original textbox strings separately; using detector text to repair digits would be unsafe.

## Footnote fidelity

The original page has a 9-point numeric span `50.5` and a separate 6-point superscript-flagged `a`. The page also contains the definition beginning `aThis amount accounts for all processes ranging from equipment manufacturing to energy-based operational consumption.` The exact spans/bboxes/font attributes are in [the raw receipt](./ORIGINAL_PAGE_LINES.json).

This confirms visible marker and definition text in the **original page**, not a production footnote interpretation. The table packet contains neither that definition nor a caption binding nor a footnote-to-table receipt. The raw page notes are intentionally saved as unbound observations.

`scientific.NUMBER` does not recognize `50.5a` as an original standalone numeric token. This is a deliberate token-boundary constraint; weakening it globally could treat a unit suffix, unresolved marker or unrelated model token as a validated operand. Current `fact_value` rejects the marked cell. The unmarked Gemma2 cell still lacks a reliable carbon header and source-role association. No claim that both correct operands pass is justified.

## Targeted extraction checks

Four offline detector calls: one existing WattBot packet extraction and one each of `Page.find_tables(strategy='lines')`, `'lines_strict'`, and `'text'` on the same original page. All three strategy observations returned the same malformed external header and 9×6 matrix in this installed environment. Changing the detector strategy alone is not a demonstrated fix. No index search occurred.

Existing pdfplumber is unavailable in both the project virtual environment and system Python. Existing Docling table-structure source was inspected, not instantiated: its enabled constructor can download TableFormer artifacts and requires additional model packages. Actual Docling recovery of this page remains **UNVERIFIED**; no dependency/weight installation was authorized or attempted.

## Earliest confirmed blocker

**Table structure/association extraction**, followed by unresolved numeric marker applicability and model-column role binding. Retrieval already retains the relevant native paragraph under A. Adding a permissive number parser or trusting `scope_rationale` cannot fix the missing structural receipts. Historical initial retrieval candidates remain UNKNOWN; this task does not revise historical retrieval claims.
