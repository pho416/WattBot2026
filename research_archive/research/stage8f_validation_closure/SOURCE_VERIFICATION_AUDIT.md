# Source verification audit

## Frozen cohort and annotations

The 24-question source cohort SHA-256 is `024405bb092faf290e51e741b0c4387bbfdb3b2d47dba69a2c2d1c8fe4b18670`. The deterministic split SHA-256 is `d81c293df99c2ed4ef2f98f287d2129b3bc5689734dfbde9ed818ef406bf4cc0`.

Development IDs: q424, q029, q045, q529, q429, q072, q032, q538, q489, q097. Reserved IDs: q446, q016, q066, q407, q506, q440, q423, q467, q393, q504, q541. Selection used IDs and the frozen deterministic procedure, not answers or retrieval outcomes. Reserved questions and their labels were not accessed.

Six source requirements were checked against local PDFs whose SHA-256 matched the pinned corpus manifest, with page text and source spans recorded: q045/agl2025 p.4; q529/argerich2026 p.5; q032/li2025b p.2; q538/griggs2024 p.1; q489/wu2021a p.6; q097/han2024 pp.8-9. Four requirements remain UNKNOWN: q424, q029, q429, q072. UNKNOWN is excluded from metric denominators. `EVIDENCE_ANNOTATIONS.json` holds source excerpts, document hashes, pages, and spans.

## q085 partial table relation

The local authenticated `patterson2021.pdf` SHA-256 is `89b7f0b905caffc9d43f2dcbdd08c517bcfc02ab963417f7e9facf8b35b876b3`. On physical page 6, the sidecar identifies a 24-by-7 grid and authentic PDF table geometry. Its Energy Consumption (MWh) row is row 16; the row-label cell, all six model values, and header row cells have bounding boxes. GPT-3 is column 6 and contains `1,287`; GShard-600B is column 4 and contains `24.1`. This particular row/header/value relationship is source-verifiable from the original page and recorded geometry.

The complete table still has 10 of 168 cells without bounding boxes, so the whole-table status remains `AMBIGUOUS_BINDING`. The existing adapter only emits `verified_table_text()` for a wholly `VERIFIED_STRUCTURED` table and has no partial-row export contract. We did not weaken that gate or add question-specific runtime handling. The q085 relation remains a manually verified audit result, not evidence injected into the evaluated runtime.

## q389 table control

The local `kim2025.pdf` SHA-256 is `6291040779f4ca65f677dc055bf2adb2cca2dcc64a32644ba4c5347b4d850ddc`. Physical page 9 has separate throughput tables and noisy/split extracted numeric strings. The sidecar remains `PARTIAL_STRUCTURE`; values were not normalized or repaired. The q389 relation remains uncertain.

## Table retrieval during independent evaluation

Across the ten development questions, the retrieval audit found one `VERIFIED_STRUCTURED` candidate (`talukder2026:pdf7:table0`, q029), four `AMBIGUOUS_BINDING` candidate observations and three `PARTIAL_STRUCTURE` candidate observations. q029 is UNKNOWN. The verified table was selected in G_P, F_O and G_O, but its requirements cannot be scored. No table was selected for the six source-verified questions; table binding correctness and table coverage on independently evaluable requirements are UNKNOWN / not evaluable, not zero performance.

Rendered q085/q389 source pages are retained as review aids. Document hashes authenticate source identity, not every extracted passage or scientific claim.
