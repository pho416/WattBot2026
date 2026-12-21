# Table geometry validation — PASS

Original pinned [Gao PDF](../../../data/papers/gao2025.pdf), physical page 21 (printed page 13), SHA-256 `b9f2d340332db8ad0dcfb12ba3b3605a8801800c06df9dde51123e261bdbd2d8`.

The actual source ruling boundary is `[90.0, 130.16998291015625, 522.0, 273.1500244140625]` in unrotated PDF points. The source header/body separator is y=168.6300048828125. Original caption lines occupy approximately y=98.07–124.22, above the top rule; they are excluded from the header. The adapter recovers one header band, six body rows and six columns.

| Column | Original header fragments |
| --- | --- |
| 0 | Developing / company / or entity |
| 1 | Model |
| 2 | Estimated / parameters / (billions) |
| 3 | Release / date |
| 4 | Energy consumption / (megawatt-hours [MWh]) |
| 5 | Metric tons / carbon dioxide / equivalent (tCO2e) |

The column bands are `[90.0, 143.0116577, 210.5085144, 273.9734802, 332.0443115, 440.9674683, 522.0]`. Native internal proposals agree with original rule-segment edges within the generic 2.5-point stroke tolerance. Body bands are delimited at y=168.6300, 184.6200, 210.7200, 226.2000, 241.6800, 257.1600 and 273.1500. Original glyph origins independently establish row membership; original span containment establishes columns.

| Row | Company key | Model key | Energy column 4 | Emissions column 5 |
| --- | --- | --- | --- | --- |
| 0 | BigScience | BLOOM | 433.2 | 50.5a |
| 1 | Google | Gemma2 | Not availableb | 1,247.61 |

Both company and model identities are retained, rather than asserting that the first column is the model. No caption fragment appears in the canonical header. The original subscript `2` in `tCO2e` survives span reconstruction. All raw glyph/source fragments, coordinates, rules, cell offsets, caption and local notes are in [ADAPTED_TABLE_PACKET.json](./ADAPTED_TABLE_PACKET.json).

Generic PDF fixtures pass for multiline headers, geometrically supported merged parents, explicit rejection of ambiguous merged parents and orphan/cross-column spans, nearby tables, missing units, inconsistent column proposals and missing source boundaries. The prior malformed native extraction is unchanged with the option disabled.

Exact remaining limitations: unruled boundaries, unsupported rotated grids, missing independent column ruling support, ambiguous associations and unsupported note layouts fail closed. The other inspected candidate, Cottier page 17, remains rejected with `Unresolved columns: proposed bands lack original ruling support`; its unverified structure is not used for q222. These are explicit per-packet limitations, not a failure of the verified Gao chain. No geometry or table association is invented.
