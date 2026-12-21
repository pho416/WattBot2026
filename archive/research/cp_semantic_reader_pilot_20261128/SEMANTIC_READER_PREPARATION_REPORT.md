# Extractive Reader closeout and minimal Semantic Reader preparation

The Extractive Reader is closed as failed. The diagnostic below combines six originally completed Reasoner responses with six later repair-only responses. It is a separate complete-case diagnostic; the original blocked-pilot results and acceptance gates remain untouched. No additional extractive tuning or paid calls.

| Measure | Native A (43 saved exact-body responses) | Extractive B (12 diagnostic responses) |
|---|---:|---:|
| Official macro score | 0.6901 | 0.5611 |
| Answer accuracy | 0.6667 | 0.5000 |
| Citation precision | 0.7479 | 0.7083 |
| Citation recall | 0.7743 | 0.7500 |
| Citation F1 | 0.7515 | 0.7222 |
| False abstentions, expected question count | 0.333 | 1 |
| Genuine NA correct | 2/2 in all native observations | 2/2 |

Positive Flip Rate 0.0%; Negative Flip Rate 25.0%; Net Recovery -16.7%; Baseline Preservation 75.0%. Flip weights use each question's native correct fraction p: positive=(1-p)×B-correct, negative=p×B-wrong; divide positive by total native-wrong weight, negative by native-correct weight, net by 12. Native means are computed per question first, then averaged equally; no cherry-picking.

Empirical oracle headroom (not achievable without an oracle): native best-of-observed scorer accuracy 10/12; union with B 10/12; new correct-answer complementarity 0. Mean per-question best observed official score rises from 0.8206 to 0.8222; the 0.0017 union gain is q150's citation-scoring improvement, not a new correct answer. q150 already had the same answer in all native samples, and source support must be judged independently of scorer references. Oracles use evaluation labels and cannot constitute a deployable selection policy.

| Question | Native correct/n | B answer | B scorer correct | Native mean score | B score |
|---|---:|---|---|---:|---:|
| q009 | 0/4 | [117,129] | no | 0.050 | 0.050 |
| q029 | 0/4 | 10 | no | 0.117 | 0.117 |
| q052 | 1/4 | 2.907 | no | 0.438 | 0.250 |
| q183 | 3/4 | 2.9 | no | 0.812 | 0.250 |
| q176 | 1/3 | public oversight and market responses | no | 0.500 | 0.250 |
| q190 | 3/3 | CodeCarbon | yes | 0.878 | 0.867 |
| q004 | 4/4 | 40 | yes | 1.000 | 1.000 |
| q061 | 3/3 | is_blank | yes | 1.000 | 1.000 |
| q112 | 3/3 | is_blank | yes | 1.000 | 1.000 |
| q150 | 4/4 | [304,360] | yes | 0.870 | 0.900 |
| q264 | 4/4 | 4 | yes | 1.000 | 1.000 |
| q252 | 2/3 | is_blank | no | 0.617 | 0.050 |

The six original blocked Reader outputs were repairable as exact source-character spans, but their original blocked results remain failures in the original pilot. Note audits found q009 a missing GPT-4 antecedent, q029 an omitted hydropower qualification, q004 headerless table rows, q112 a metaphor unrelated to animal weight, and q252 an omitted server antecedent; q176 preserved its explicit relationship. These structural and semantic observations do not prove individual score changes were caused by notes. q052/q183 numerical variants and q176/q252 outcomes were already seen under native inference; source-supported precision and scope ambiguity must be separated from scorer agreement.

## One minimal semantic Reader

The frozen prompt in `repro/semantic_reader/pilot.py` asks for concise semantic observations with existing source IDs, including relationships, entities, metrics, time/population/method scope, qualifiers, assumptions, statistical quantities, alternatives and supported causality. It allows synthesis and supported preference while prohibiting final answer generation, forced operand assignments, final calculation and abstention decisions. It asks not to reproduce supporting passages; original evidence remains available. A valid empty observation array is allowed. No semantic verifier is implemented: valid IDs do not prove entailment, and a Reader can still produce unsupported synthesis or anchoring.

The Reader receives the full original CP user message as data, including all text, native prompt, placement-corrected evidence, tables and visual observations, with its own system instruction. It uses the identical model, pinned wafer/us route, temperature, medium reasoning and max output settings as the native base. Reasoner assembly inserts supplementary notes immediately before `JSON Answer:`, preserving every byte of the original message outside the inserted block, native system message, source identities and order, answer/citation schema and serializer. The inserted preface says original evidence is authoritative and interpretations may be incomplete or mistaken.

Handling is predeclared: malformed/nontext/oversize JSON or invalid top-level schema falls back to explicit empty notes; a valid empty array proceeds; individual malformed observations, unknown IDs or boundary-injection content are excluded individually and recorded with their contents. Remaining valid observations are not changed. Wire-limit blocks are recorded and counted as failures; there is no evidence eviction. No source text is matched verbatim and no claim is automatically verified. Fallbacks, exclusions, uncertain calls, and blocked cases remain in the evaluation; manual review must independently assess factual fidelity, relation accuracy, qualifiers, scope, competing evidence, completeness, unsupported claims, anchoring and overqualification.

## Integrity, gates and cost

12 independently constructible Reader bodies are frozen in `SEMANTIC_READER_REQUESTS.jsonl.gz`, with full canonical and wire SHA-256s. The 12 dependent Reasoner requests have frozen base hashes and assembly rules, but final body hashes depend on unknown Reader output and must be frozen before a future dispatch. All 12 synthetic assemblies recovered the original native message exactly after removing the note, preserved model/routing/serializer, and met the existing wire guard. Maximum Reader wire size: 179,049 bytes; maximum conservative 6× note-escape Reasoner envelope: 203,176 bytes. Maximum public-template Reader input: 41,926 tokens, before 8,192 output. Provider hidden framing remains unverified. A public endpoint snapshot confirms wafer/us, context 1,048,576, and the configured input/output ceilings; recheck before future calls.

The frozen gates in `SEMANTIC_READER_GATES.json` require a positive official macro delta vs A; no wrong answer on all-native-correct controls q004/q190/q061/q112/q150/q264; no severe per-question regression; no increase in false abstentions; both NA cases correct; no lower macro citation recall; preserved input/output integrity; and independent manual semantic-note review. Blocked cases count as failures with a declared zero analysis penalty, not as official scored responses. Report B comparisons and empirical oracle only as descriptive diagnostics; no automatic promotion. q004’s historical regression remains unwaived.

The 24-call expected cost is $0.042116404; plus 10% is $0.046328044. It uses per-question billed extractive Reader and Reasoner output including reasoning, plus actual measured prompt inputs adjusted for public-template changes, and assumes 500 semantic note tokens. This is an empirical proxy, not an observed semantic Reader output distribution. The per-request conservative reservation is $0.041844736, projected sequential peak $0.082516092 and sum of reservations $1.004273664. The peak is a planning estimate, not a guaranteed completion bound. Any future dispatch requires an explicit hard cap, renewed endpoint verification, sequential settlement and safe stop; q057’s $0.008842312 reservation remains separate and untouched.

Focused tests: `python -m pytest -q tests/test_semantic_reader_pilot.py tests/test_prompt_placement.py` — 9 passed. No paid calls, CP changes, zero-touch exposure or Stage 19.
