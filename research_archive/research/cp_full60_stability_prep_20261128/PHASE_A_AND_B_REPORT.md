# Structured candidate generation: Phase A and Phase B preparation

## Phase A: completed offline, no inference

Nine exposed CrossPaper cases plus q004 were processed in shadow mode. Five existing unbounded outputs were reused after verifying their model-visible CP bodies match the pinned bodies, and five missing case outputs were generated using existing ECLL demand/ledger helpers and the existing source-grounded extractor. The generated artifact was frozen **before** applying existing annotated occurrence labels. Original CP requests and answers were not modified.

| Case | Shadow candidates | Existing CP prediction correct? |
|---|---:|---|
| q009 | 65 | No |
| q029 | 172 | No |
| q056 | 28 | Yes; qualitative control |
| q086 | 99 | Yes; qualitative control, citation F1 0 |
| q134 | 81 | Yes |
| q149 | 113 | Yes |
| q150 | 77 | Yes; citation F1 0.5 |
| q156 | 212 | Yes; source/scope ambiguity, citation F1 0.5 |
| q221 | 68 | Yes |
| q004 | 64 | Yes in matched evaluation; historical regression remains unwaived |

All 979 extracted candidates passed the nearest source-tag and value-offset integrity check; all roles are marked unknown. This is not a semantic source-support or qualifier test, nor a selection result. The prior annotation inventory covers 15 occurrences in six of these cases: **11/15** found — q009 3/3, q029 3/3, q149 2/2, q150 3/3, q156 0/2, q221 0/2. These are known, post hoc diagnostic labels, not a blind recall estimate for the remaining cases. q156 includes an absent required passage and table binding limitations; q221's two table values are in the CP context but were not extracted by the adjacent-unit scanner. The unchanged baseline cannot meet the frozen gate requiring improved coverage over that same unbounded view. Phase B is prepared only because explicitly requested, not because this gate passed.

`PHASE_A_CANDIDATES_FROZEN.json` is the frozen generation artifact; `PHASE_A_DIAGNOSTIC_EVALUATION.json` is the subsequent labeled diagnostic. No paid calls, selection or verifier.

## Phase B: actual candidate-generation requests, not dispatched

`PHASE_B_STRUCTURED_M1_REQUESTS.jsonl.gz` contains ten fully assembled requests: nine CrossPaper cases and q004. Each uses the existing M1 model and pinned wafer/us configuration with no fallback and the same provider ceilings, but is a **separate candidate-generation task**, not a CP request or CP prompt change. Its system/schema request structured candidate facts, provenance, scope, qualifiers and ambiguities, and forbid selecting operands or computing a final answer. The original CP evidence is preserved byte-for-byte in two chunks and every source tag is in the same sequence. The native answer instructions are replaced for this separate candidate-only task. All ten canonical and wire hashes, source-tag sequences, and the 256,000-byte wire guard pass; no evidence was evicted. Provider-specific tokenizer/framing bounds and current endpoint limits remain to be verified before any dispatch. Structural ID/offset checks will not be treated as semantic entailment.

Current local snapshot prices are $0.036/M input and $0.50/M output. Using twelve historical semantic-reader calls as a proxy (mean 1,158.08 output tokens including 765.33 reasoning tokens), scaled by each actual request wire size and with no cache discount: expected **$0.017670527**; expected +10% **$0.019437580**. Conservative per-request reservation **$0.041844736**; estimated sequential peak **$0.057860459**, or **$0.066702771** including existing q057 liability if the same cap applies; conditional sum **$0.418447360**. These are estimates with task differences, not guarantees. Revalidate provider pricing, limits and budget before any separate authorization; the required reservation exceeds the expected total. Human evaluation is unpriced. No Phase B request was sent.
