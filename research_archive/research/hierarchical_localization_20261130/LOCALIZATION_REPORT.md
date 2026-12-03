# Source-hierarchy resolution and fine-grained scoring — report

Built on `GROUP_PROMOTION_REPORT.md` (accepted, unchanged) and all earlier A/B/C artifacts (preserved). Zero paid calls. The 4-call q029 experiment was **not** dispatched. Frozen CP and Exact Adaptive E5, q004's unwaived regression, q150 fail-closed, q057's liability (counted once) and the USD 0.350 cap are untouched. No Stage 19 or protected questions.

## WP1 — Hierarchy recovered from existing artifacts

The pinned Kohaku native index (`backbone_duel_20261114/kohaku_index/native.db`, 91,340 nodes, read-only) stores `kind`, `parent_id`, `child_ids`, page and `source_sha256` per node. Wire blocks map to nodes by **exact text equality within the same document** (`map_nodes.py`). Unique matches only; ambiguous or absent matches stay unresolved.

| Context | blocks | uniquely mapped (sentence / paragraph / section) | ambiguous | unresolved |
|---|---:|---|---:|---:|
| q029 | 100 | 80 (42 / 35 / 3) | 1 | 19 |
| q004 | 65 | 54 (18 / 27 / 9) | 0 | 11 |
| q025 | 68 | 46 (19 / 21 / 6) | 0 | 22 |
| q052 | 87 | 67 (30 / 32 / 5) | 0 | 20 |

- All 11 checked sentence seeds resolve to a sentence node whose `parent_id` paragraph is also an emitted wire block. In every one, the authenticated parent is the **same block** as the earlier wire-literal containment parent. The earlier tier is therefore confirmed by an independent source, not just by byte containment. Examples are in `BLOCK_NODE_MAP_target4.json`.
- **Unresolved:** all `Pinned-PDF table grid` blocks (not Kohaku nodes; the literal table id is all that exists), and blocks whose text has no unique node match. No row, cell or footnote node exists, so table rows are **unresolved** to source nodes. Their row/header relation is the serialization's own markdown separator.
- Other upstream artifacts: the ECLL ledgers (`stage18b_*`, q029/q052) carry node ids but no per-block emission link, and the observer reports 0 bindings. Child Descent, C2 and Table Recovery receipts do not appear in these four contexts. Sentence Stitching works on this same hierarchy but is not applied in the frozen wire.
- **q029 seed identities** (1-based wire ordinal = `original_position` in `CONTINUOUS_SIGNAL_RESULTS.json`; builders use 0-based internally and print +1): **3** = `amazon2023:sec42:p92:s1206` (AWS global WUE 0.18; annotation "AWS 0.18 short operand"); **60** = `li2025b:sec4:p15:s106` (Li U.S. average consumption ≈3.1 L/kWh; "Li 3.1 short operand"); **99** = `li2025b:pdf5:table0` (U.S. Average EWIF 3.142; no Kohaku node). Parents: 3→4 (`amazon2023:sec42:p92`), 60→61 (`li2025b:sec4:p15`). Verified in `test_localization.py`.

## WP2 — CPU Qwen scoring (actually run)

Same checkpoint (`Qwen3-VL-Reranker-2B@4bd860ac`), generic instruction C, full question as query, the same prompt template. **Parity check:** three previously cached units re-scored in the restored VLM venv differ by ≤1.9e-6.

Inventory (`INVENTORY_FROZEN*.jsonl`, SHA-256 files written **before** any new scoring): U1 existing short blocks (cached scores reused, **not** rescored: 42/18/19/30 in q029/q004/q025/q052); U2 sentences of every mapped paragraph or section block with a positive cached block margin, plus annotated seed-parent paragraphs (development inclusion); U3 every row of every table grid, with the table id and all header/unit lines above the separator. q004/q025/q029 were scored smallest-first: **361 units, 584 s, 0 errors**. The q052 control (69 units, 108 s) was justified by the runtime. Total inference was **701 s of the 1,800 s cap**. No score is derived from a block score.

## WP3 — Does finer scoring discriminate better? (`FINE_VS_WHOLE_ANALYSIS.json`)

Labels come from the existing role store; a few sub-block labels are manual diagnostic labels (e.g. the U.S. Average row) and were never used for selection. Pool sizes differ, so pairwise counts are descriptive, not a test.

- **q029 — not reliably localized.** The top four fine units are all Han's derived U.S. WUE sentences (+1.09, +1.09, +1.02, +0.86). The AWS operand (U1) ranks 5th (the same +0.80 as its whole block). The Li "definition" sentence (+0.51) ranks 13th. The U.S. Average row ranks 22nd (+0.26, essentially its whole-table +0.28). The Li prose operand ranks 49th (+0.03). **Within** the table, the needed row is localized: the only positive data row of 19 (next best −0.09). Header context matters: the same row scored +0.52 with one header line (earlier probe) and +0.26 with the full header block. Scope, definition and competing-quantity separation is **not** achieved.
- **q004 — regression persists.** The Strubell operand-bearing unit scores −1.145 (rank 39/63), below its whole block (−1.017). **No** sentence in that parent is positive (best −0.55). Contextualized scoring does not recognize the necessary operand. KVault gives this table-like text no headers beyond the text itself.
- **q025 — distinguished, but by already-short blocks.** The PPA-share sentence (+2.14) sits above the capacity sentence (+1.43), so the measurement is separable by 0.72 margin. Both are U1 blocks scored before; the new sentences added nothing (Wu parent: 1 positive sentence of 36).
- **q052 — partly.** The mean-2.9 sentence is first (+1.73). Related statistics are still positive (least-efficient 11.4: +0.92; the Table-2 inference sentence: +0.83). The splitter also produces fragments (`2.9 kWh).` = −0.30), so a fragment unit is not a valid measurement unit.

**Counterexamples/regressions:** q004 (above), q029 competitors outranking operands, q052 fragments. No pool shows finer scoring ranking labelled operands above labelled competitors better than whole-block scoring did. Fine scoring found one real gain: row localization inside the Li table.

## WP4 — Vertical context vs incidental content

Each seed's authenticated parent paragraph, with all of its sentences scored:

| Parent | sentences | positive | positive share of chars |
|---|---:|---:|---:|
| q029 amazon2023 p92 (AWS) | 36 | 1 | 4.6% |
| q029 li2025b p15 (definitions) | 32 | 6 | 17.8% |
| q004 luccioni2025c p5 | 26 | 4 | 21.5% |
| q004 strubell2019 p14 | 23 | 0 | 0% |
| q025 luccioni2025a p6 | 28 | 1 | 3.8% |
| q025 wu2021b p7 | 36 | 1 | 4.0% |
| q052 luccioni2024 p7 | 15 | 8 | 58.8% |

In 6 of 7 parents, 78–100% of the text is non-positive, i.e. incidental. Whether any of it is a necessary qualifier is not established; the AWS sentence is self-contained (value, unit, year). The existing short block is already the smallest admissible atomic unit, and parents and tables must move whole, so a smaller promotable unit than the short block does not exist. Horizontal relations (operand A with operand B) were evaluated only via the labelled development roles; no runtime estimator exists.

## WP5 — Revised diagnostic group D (`REVISED_D_REQUESTS.jsonl.gz`, `REVISED_D_METRICS.json`)

D = the same fixed seeds first (B's order), then the **authenticated** parents as a tail, everything else unchanged. Same strict integrity checks. Seed sets are unchanged. Token gaps:

| | seed→parent B / C / D | operand↔operand B / C / D |
|---|---|---|
| q029 | 3→4: 5,807 / 72 / 4,985; 60→61: 27,316 / 40 / 5,958 | 3–60: 72 / 1,117 / 72; 3–99: 112 / 2,153 / 112; 60–99: 40 / 1,036 / 40 |
| q004 | 1→2: 991 / 109 / 991 (D≡B byte-identical) | 1–39: 109 / 1,263 / 109 |
| q025 S2 | 15→16: 4,264 / 49 / 49 (D≡C) | — |
| q052 S1 | 10→6: 1,583 / 754 / 69 | — |

For q029 neither distance can be optimized without the other: C minimizes seed→parent (40–72) but raises operand gaps ~15–30×; D preserves operand gaps but leaves parents 5.0–6.0k tokens away. Intact parents of 1.4k+ tokens each guarantee this trade-off. The q009 context is not authenticated here and has no D. D is a diagnostic only.

## WP6 — Decision

- **Scoring granularity: not the dominant limitation.** Where units were already short, fine = whole by construction. New sentences/rows mostly add competitors or topical positives. Only q029 table-row localization improved.
- **Authenticated source relationships:** resolved for sentence→paragraph (the earlier tier is now confirmed). Remaining gaps are tables (no nodes) and the ~20% unresolved blocks.
- **Dominant for contextualized promotion: atomic serialization boundaries.** The authenticated parent is 78–100% incidental yet cannot be split, so promotion trades operand adjacency against context adjacency (C vs D).
- **Dominant for localization: scorer signal on competing quantities** (q029 Han > operands; q004 operand negative), not unit size.
- **Unmeasured:** all downstream behavior.

**No gold-free localization policy is recommended**; none of the evidence supports one, and I did not invent one.

**Extractive prefixing** (separate presentation hypothesis, not implemented): it could keep the intact parent where it is and present the authenticated seed sentence in a fixed position, but it duplicates evidence text and so needs a new multiplicity contract. It would not supply semantic authentication, since the authenticated parent says nothing about which context is necessary. Evaluate it only after the next step.

## One recommended next step

**q029 B vs D**, 2 interleaved samples per arm (4 new M1 calls, forecast ≈ $0.0042; cap headroom remains $0.0502 after the q057 liability). It is a cleaner contrast than B vs C: B and D share operand adjacency exactly (72/112/40) and differ only by the presence of the authenticated parents near the front, so it isolates parent context from operand adjacency. The historical A samples (3 × answer 10) remain the baseline. This needs your explicit approval, and q004's D≡B means it adds nothing there.
