# Native-mechanism audit of the cloned research RAG systems (2026-12-04, USD 0)

Status levels: L1 cloned, L2 algorithm understood (source read), L3 native mechanism executed, L4 native mechanism evaluated on WattBot, L5 in production.

| System | L1 | L2 | L3 | L4 | L5 | Evidence |
|---|---|---|---|---|---|---|
| PaperQA2 (c692d0d) | yes | yes | **yes**, full agent with a real LLM (paper_search, gather_evidence RCS, gen_answer) | **yes**: 8 dev 6/8; 18 exposed 10/18, 0.594 | no (control) | backbone_duel_20261114/confirmation |
| KohakuRAG (f3d27c8) | yes | yes | yes | yes: 10/18, 0.594 | partly (node store and FTS5 only) | same |
| OpenScholar (0e9b8fb) | yes | yes | no | no | no | src/open_scholar.py read |
| EviRAG (evirag-bench) | yes | yes | no (Rust/Ollama never built) | ported pieces only | no (sprint ports, not uploaded) | src/pipeline.rs, graph.rs |
| APEX/CRAG-KDD | yes (Windows) | partial | no (no licence) | no | no | |
| IRCoT, HippoRAG, S2G, SURE | yes | yes | no | no | no | |
| BensonAnalyst | yes | partial | no (helpers only) | no | no | |
| ElectricSheep | no (unreachable) | paper | no | no | no | |

## What the original mechanisms actually are (source inspection)

**PaperQA2 RCS.**
- Retrieve evidence_k=10 chunks. Each chunk then gets its own LLM call that returns JSON with a summary of about 100 words and a relevance score from 0 to 10.
- The top answer_max_sources=5 contexts with score at least 1 go to qa_prompt. The agent repeats search, gather and answer.
- This was executed natively and evaluated on WattBot (see above).
- On the 8 overlap questions that are allowlisted and exposed, production is right on 7 and native PaperQA2 on 2. **PaperQA2 was right on no question production missed.**
- Production's one miss there is q432, and PaperQA2 missed it too.
- It loses because the ~100-word summaries drop exact operands and units, and only 5 sources are kept. WattBot needs exact values and conventions; PaperQA2's benchmark task (LitQA2) is multiple choice.

**OpenScholar self-feedback.**
- The model critiques its own long-form answer from the question and the answer alone (no passages), producing up to 3 feedback items. It then edits the answer using the passages.
- Feedback that asks a follow-up question triggers keyword retrieval through Semantic Scholar or peS2o. That path is commented out at line 658 and would use an external corpus, which the competition rules forbid.
- The edit prompt is tuned for coverage and organisation of a literature-review paragraph. Nothing in it decides between two candidate values.

**EviRAG multi-view and disagreement handling.**
- An intent classifier labels each question "contested" or "resolved".
- **Resolved questions** (every WattBot factoid) take a plain path: precision query, top-10 retrieval, then "answer concisely ... cite passage IDs".
- **Contested questions** take the claim graph, then multi-view synthesis.
- The multi-view prompt says explicitly "Do not resolve the disagreement into a single answer". The paper describes the output as views plus a controversy class (ED/PI typology).
- So the original has **no disagreement-aware single-answer decision**. Our 2-of-3 vote and CDA-7 rules were our own construction, not a reproduction.
- The native behaviour for WattBot questions is close to our production M1 path already.

## Consequences
- Earlier ports that failed (claim table −0.0054, graph with no change) are not evidence against EviRAG. They are also not evidence for it, because EviRAG's native mechanism does not target single-answer QA.
- The one validated mechanism that was run natively (PaperQA2 RCS plus agent) already has a negative WattBot result. Re-running it would repeat a historical evaluation.
- The remaining answered-question errors (q011, q045, q103, q291, q432, q441) are failures of answer convention or span (range vs scalar, list format, span length) and of selecting between competing measurements. None of the inspected native mechanisms targets these.

## Decision
- No paid native experiment. Spend USD 0; remaining authorisation is about 0.807.
- 0.904 (`submission_final_20261203`, d7673bcd…) and all other candidates are unchanged.
- No submission produced.
