# Exact implementation pattern map

| Source/function | Reuse/extension | Distinction |
|---|---|---|
| `wattbot/planning.py::analyze` | Existing question-only entity/scope hints; remove generic capitalized prefix words and separate comparison clauses | Not a trained entity resolver. Possessive company attribution is not automatically a separate model operand. |
| New `wattbot/scope_selection.py::{requirements,local_views,ScopeSelector}` | Source-local alias/year/scenario/metric/quantity observations; marginal uncovered-role reservations and possible conflicting alternatives | Navigation heuristic, not entailment, verified semantic operands or rewritten evidence. |
| `kohaku_recovery.recover_question_pages` | Save already visited paragraph nodes when flag enabled; choose next candidate by uncovered roles, update after successful packing only | Same candidates/documents/6added packets/byte/request limits. Flag off preserves previous B behavior. |
| `recover_incomplete` | Pass the new flag within original callback before second proof | Existing native query, rate recovery and original-page tables unchanged. |
| `KohakuWattBot.__init__/refine_native/answer` | Strict default-off controlled-experiment flag, callback wiring and internal provenance | No active production config, source receipt or budget change. |
| Kohaku `KVaultNodeStore.get_node/get_context`, `StoredNode.child_ids` | Original hierarchy, parent context, node/page/PDF provenance | HEAD f3d27c8d24616b75508795766355632640979e5b; Apache2 declared in pyproject, no root LICENSE. Call existing native APIs; no new copied source body. |
| PaperQA `VectorStore.max_marginal_relevance_search` | Source-backed relevance/diversity/marginal-gain pattern informs reservations | HEAD c692d0dfeac4a0296599f7fe21a253a58b7ac12a, Apache2. No embeddings/MMR code imported, new PaperQA stack or summaries substituted for evidence. |
| OpenScholar `rerank_paragraphs_bge` / `reranking_passages_cross_encoder` | Preserve source index mapping and bounded shortlist principle | Local Apache2 snapshot without Git HEAD; no learned weights, popularity bias, remote paper search or cross-encoder added. |
| FinQA `Convert.convert_test`, `table_row_to_text` | Source score/coverage ordering under finite budget; original row+header navigation | HEAD0f16e2867befa6840783e58be38c9efb9229d742 MIT. Renderer already integrated; no train-gold insertion/program generator copied. |
| TAGOP `get_continuous_tag_slots` | Existing unique quote character grouping remains downstream | HEAD870accc41953dcde885aabeb963d94aabdc0fbc3 MIT. Not trained TAGOP tags/operators/scales. No duplicated helper. |
| `source_selection.evaluate_source_bound`, `scientific.evaluate_proof`, `numeric.calculate`, serializer | Unchanged final authority for source coordinates, units, Decimal operations and used citations | Candidate compatibility flags never authorize a value, relax abstention or fabricate citations. |

No external clone, package install, model weights or index rebuild. Local source
pins/maps were verified previously and native HEADs rechecked in this task.
