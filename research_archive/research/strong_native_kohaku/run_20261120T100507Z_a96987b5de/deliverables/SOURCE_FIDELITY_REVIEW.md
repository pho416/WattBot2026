# Source fidelity review

The experiment used native Kohaku retrieval and native structured-answer parsing only; Scientific Proof was called zero times. For every nonblank answer, the production adapter required all emitted citation IDs to be document IDs in the same retrieved evidence set. This is a document-level citation boundary, not independent claim-level scientific proof.

| ID | Control cited IDs valid in retrieval | Treatment cited IDs valid in retrieval | Shared packets | Claim-level review |
|---|---|---|---|---|
| q209 | True | True | 58 | Not independently certified by the native citation validator |
| q284 | True | True | 62 | Not independently certified by the native citation validator |
| q341 | True | True | 52 | Not independently certified by the native citation validator |
| q101 | True | True | 76 | Not independently certified by the native citation validator |
| q494 | True | True | 66 | Not independently certified by the native citation validator |
| q113 | True | True | 58 | Not independently certified by the native citation validator |
| q037 | True | True | 48 | Not independently certified by the native citation validator |
| q389 | True | True | 32 | Not independently certified by the native citation validator |
| q432 | True | True | 66 | Not independently certified by the native citation validator |
| q214 | True | True | 68 | Not independently certified by the native citation validator |
| q187 | True | True | 52 | Not independently certified by the native citation validator |
| q464 | True | True | 68 | Not independently certified by the native citation validator |
| q288 | True | True | 76 | Not independently certified by the native citation validator |
| q433 | True | True | 52 | Not independently certified by the native citation validator |
| q447 | True | True | 70 | Not independently certified by the native citation validator |
| q508 | True | True | 54 | Not independently certified by the native citation validator |
| q085 | True | True | 66 | Not independently certified by the native citation validator |
| q170 | True | True | 64 | Not independently certified by the native citation validator |
| q215 | True | True | 42 | Not independently certified by the native citation validator |
| q470 | True | True | 40 | Not independently certified by the native citation validator |

A valid retrieved document citation does not prove that each answer claim is supported by a passage. Native Kohaku has no source-bound scientific proof in this experiment. No candidate is promoted based on this comparison.
