# Root cause: transcription/geometry is not scientific operand binding

Source paths inspected: [fact_value/evaluate_proof](../../../wattbot/scientific.py#L80),
[evaluate_source_bound](../../../wattbot/source_selection.py#L131), existing
evidence-selection requirements, scope-role parser, table/header validation,
Decimal executor and citation serializer. ROUND2D's A context and recovery code
are reused unchanged; C remains OFF.

`fact_value` verifies source coordinates, cell/header geometry, numeric tokens,
unit anchors and magnitude. Its `scope_rationale` must be nonempty but is explicitly
**model-assessed**, not independently checked. `evaluate_source_bound` adds exact
span recovery and the existing request-rate guard, not generic model/year/boundary
compatibility. Division can cancel dimensions for two wrong but valid quantities.
Thus131/30 and a real Luccioni citation can pass while representing the wrong model.

## What the new guard actually establishes

The new default-OFF verifier checks each used numeric fact against parsed question
roles using its validated row label or value-bearing original sentence, selected
column header/unit, local caption, explicit aliases, years and scope/boundary cues.
Model-written rationales cannot override conflicts. Positional roles for simple
division/subtraction/pairs must agree with question role order; distinct source
documents are allowed. This is limited source-constraint verification, **not an
independent semantic-entailment model or universal scientific proof**.

On saved B q222 cells, baseline accepts131/30. The new guard rejects the chain,
including **Gemma2 versus Gemma2B+9B** identity incompatibility. A reconstructed
line-bound wrong proof on the **fixed A context** is also rejected. That line proof
is an analytical fixture, not a new LLM response. B's original structured-cell
proof is evaluated on B's original packets, because its table packet is absent
from A; do not pretend these are identical contexts.

## Newly verified barriers to completing the correct Gao proof

Gao native page21 has:

- `Google Gemma2 ... 1,247.61` with a correct model-generation/group association;
- `BigScience BLOOM ... 433.2 50.5a`, with the lifecycle footnote `a`;
- separate energy and emissions columns, multi-line unit header and original notes.

The existing `numbers` regex rejects **50.5a** because the numeric token is attached
to a letter. The full correct-source analytical proof fails before the new guard,
under **both** baseline and candidate. This is a numeric/source-fidelity blocker,
not an arithmetic failure or context truncation. No source text was rewritten or
footnote suffix silently stripped to force acceptance.

Flat native table text also lacks a mechanically established value-to-column link:
choosing433.2 from a row and binding it to the separate tCO2e header would be unsafe.
The guard surfaces unresolved association rather than blessing an arbitrary
header. Original structured-cell binding or unambiguous inline units are required.
Caption/footnote association can likewise be absent from an extracted table packet.

Luccioni's structured row label `BLOOM11\n16` contains citation/extraction artifacts.
Strict identity checking cannot establish that this means BLOOM without additional
faithful source association. This is **unresolved row-label normalization**, not
proof that the BLOOM model itself is wrong. Treat it as conservative-rejection risk.

## Non-regression and unresolved scope

An initial q243 false rejection was traced to using a preceding unrelated Table2
caption for a subsequent prose training measurement. The guard now recognizes its
inline-unit, value-bearing prose sentence instead. The generic regression test and
real saved q243 proof pass after this fix. q133's categorical H100/rate proof stays
valid under its unchanged existing guard. q338 is categorical benchmark-name
disambiguation; this numeric guard does not fix or validate it.

The guard does not choose authoritative sources, resolve all publication/scenario
ambiguity, validate every statistic/population/boundary paraphrase or implement
multi-hop planning. Correct Gao evidence being present at packet45 is still not
an accepted complete numeric proof. **Overall HOLD.**
