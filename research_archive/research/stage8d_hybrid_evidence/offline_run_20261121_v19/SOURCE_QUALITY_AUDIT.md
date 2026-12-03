# Source quality audit (offline, no labels)

## Run identity

This audit is bound to `offline_run_20261121_v19`, the frozen Stage 8C native-only run `run_stage8c_abc_20261120T172445Z_703a1ca2`, and cohort SHA-256 `f556ea4e4dbbce4286d4b6b7a5405b2f0ae6e6c6c59f190eb3cc3431d4c303ee`. The selected original PDFs are checked against `parsed_documents.jsonl` source hashes and their actual on-disk SHA-256. The canonical Kohaku index and original run artifacts were read only.

## q153: IEA page-boundary relation

- Pinned local source: `data/papers/iea2025.pdf`, SHA-256 `3956b80152d4aac6b659a09d0cd7671a4bd53efeeb067e4d50df4230701b33e4`.
- Physical and printed PDF pages 249–250 agree. Parsed page-box offsets identify the last body span on physical page 249 (`iea2025:pdf249:box10`) and first body span on page 250 (`iea2025:pdf250:box0`). Their original text SHA-256 values are recorded in `CROSS_PAGE_ADJACENCY.jsonl`.
- The original retrieval prompt did not contain the complete sentence. Dense retrieval contained nearby page 249/250 snippets, but neither the whole boundary span pair nor complete relation was present. U added the flattened page 250 node and other lexical nodes, but still did not place the authentic two-span relation together.
- Completion and bounded-U-plus-completion make both exact boundary spans visible. The page 249 clause states the emissions-matching condition; the page 250 continuation gives shares including “15% of other light industries.” This is a source-completeness improvement, not a newly generated or scored answer.
- Four structurally valid IEA pairs overlap lexically with the question. Only pages 249–250 contain the requested matching condition and industry share. The other three pairs (144–145, 15–16, 222–223) are retained as a disclosed precision limitation of lexical candidate ranking; they are not called relevant answer evidence.

## Cross-page completion failure in the earlier E arm

The earlier E implementation searched same-page indexed sibling paragraphs; it did not enumerate authenticated parsed body spans on the next physical page. Its same-page punctuation boundary test therefore produced zero valid candidates for a sentence whose continuation starts on the following page. v18 now reads exact page-box slices, requires the same document and pinned hash, adjacent physical pages, consecutive body reading order, an open previous clause, a lowercase/number continuation, and no intervening non-header/footer content or new section marker. It excludes image placeholders, tables, captions, footnotes, formulas, and other non-body classes. No page text is summarized or rewritten.

Two independent source continuity controls are frozen from other local PDFs: `dutt2025` pp. 4–5 (SHA-256 `2a43db8fbe94763563f7af53980e664c2325116214fd88f9e8505d4959539558`) and `dodge2022` pp. 11–12 (SHA-256 `f5ffcb4accc8b7b35def3cc110fb432bd1d36ec6552f42a29dc4c907e2e53264`). Their exact spans and page IDs are in `INDEPENDENT_BOUNDARY_CONTROLS.json`. They validate structural discovery only; no model answer is evaluated.

## Table and evidence-fidelity diagnostics

| Case | PDF → parser/index → retrieval/context finding | Interpretation |
|---|---|---|
| q085 / Patterson Table 4 | Original PDF physical page 6 geometry is cross-matched to the parser table region; parser and geometry grids agree at 24 rows × 7 columns after the parser’s embedded caption row is excluded. Header row labels columns, including GShard-600B and GPT-3; the Energy Consumption (MWh) row binds 24.1 to GShard-600B and 1,287 to GPT-3. The PDF geometry is now recoverable in the local sidecar, while the earlier native/proof packet was flattened and lacked a cell/header binding. | Evidence structure was lost between parsed table representation and the earlier answer packet. The prose rounds GShard energy to 24 MWh while the table says 24.1 MWh; ratio precision/scope still requires careful reasoning. No answer generation or correctness claim is made. |
| q389 / Kim Table V | The source PDF and geometry distinguish the 400-TPS and 600-TPS rows, selected-instance column, and Total Cost($) column. Native/proof context already contained the direct “about 280%” prose and flattened table. The new geometry sidecar’s raw PDF extraction splits numeric glyphs and does not cardinality-match the parser pipe grid. | The prior proof failure was a missing unit/header binding in the proof object, not missing retrieval. The source sidecar preserves the header/row layout but does not repair raw numeric text. It is not injected as verified cells where parser alignment is absent. |
| q214 / Luccioni + Li | Prior authentic proof traces show an invalid generated `[8,8]` coordinate pointing at one-line context and no authenticated table packet in the proof attempt. Separate table source has not established compatible CO2e versus net tCO2e, or net/gross scope. | Coordinate/source-packet issue and measurement-scope issue are distinct. More context cannot establish comparability without compatible source evidence; no scope resolution is claimed. |
| q014 / Luccioni Table 3 | The frozen dense Stage 8C context already contains `luccioni2024:sec10:p14` and related nodes. The pinned-PDF geometry table sidecar binds model name, emissions and energy columns, but its parser pipe grid does not match the 7 × 8 PDF geometry. The original parsed table text remains separately preserved, without numeric normalization. | Required model-to-metric context was already retrieved; this is not a demonstrated retrieval omission. Table geometry is a diagnostic aid, not a new verified parser grid. |
| q416 / Luccioni Table 2 | Frozen dense context contains `luccioni2024:sec6:p7` with the task/mean/std text (`text classification`, mean 0.002, std 0.001) and nearby narrative reporting 0.0023 kWh for text classification. PDF geometry identifies a table but extracts split numeric text and has no exact parser-grid match. | Relevant values and task label reached the prompt. Mapping “sentiment” to “text classification” and choosing the mean versus nearby narrative is a reasoning/scope issue, not missing retrieval. |

The source flow is therefore: original PDFs retain page/table geometry; the parsed cache retains source text offsets and box classes; the canonical Kohaku index primarily exposes flattened text nodes; dense retrieval/packing can preserve the text while losing table-cell structure; the new sidecars reauthenticate source spans and geometries but do not alter the index. A/B/Completion prompt contexts are recorded by hash and final visible node/span IDs in `RETRIEVAL_AND_CONTEXT_TRACE.jsonl`. Evidence diagnostics never reject or replace an answer.

Named diagnostic PDF page hints are used only when writing the source audit sidecar. Prompt candidate tables are drawn only from physical pages adjacent to the actual dense match page metadata; the diagnostic page hints cannot alter experimental contexts.

## Table continuation boundary

Table records are joined for prompt presentation only when both authenticated table parts are on adjacent physical pages, each table geometry touches the relevant page boundary (upper/lower quarter), column counts agree, and the parsed first-row headers repeat exactly. The prompt keeps each page portion, table ID, row/column coordinates, and raw cells separate; it does not infer cells across pages. The inspected 18 authentic table records do not contain a qualifying adjacent repeated-header pair. Thus the mechanism is fixture-tested and integrated, but no authentic multi-page table recovery success is claimed yet.

## Limits

Document hash and PDF-cell geometry authenticate source identity and extraction locations, not scientific claim support. No protected answers, answer labels, model calls, or reference-answer fields were used in this audit. The 12-question Stage 8C cohort is exposed and diagnostic only.
