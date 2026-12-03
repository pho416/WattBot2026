# Implemented source-faithful table adapter

Implemented and executed; this round measures source structure and deterministic proof acceptance, not LLM answer accuracy.

## Actual source changes

- Added [table_geometry.py](../../../wattbot/table_geometry.py): `page_lines`, `horizontal_rules`, `table_regions`, `column_bands`, `local_context`, `geometry_packet`, `validate_geometry_packet`, `numeric_cell_binding`.
- Extended [pdf_tables.py](../../../wattbot/pdf_tables.py): explicit `geometry_adapter=False` extraction option and separate geometry-packet validation. The default native packet remains byte-for-byte equal to the prior extracted receipt.
- Extended [corpus.py](../../../wattbot/corpus.py): `Corpus.recover_tables(..., geometry_adapter=False)` forwards only the explicit opt-in.
- Extended [scientific.py](../../../wattbot/scientific.py): geometry cells require explicit references, independently established row keys, their own complete column header/unit, and complete numeric tokens. A marked numeric cell has a separate annotation receipt. Decimal arithmetic and serializers are unchanged. `proof_prompt` keeps complete receipts in packets and renders bounded source navigation without duplicating all PDF span/stroke metadata.
- Extended [operand_verification.py](../../../wattbot/operand_verification.py): `source_descriptor` reconstructs multi-column identities and linked notes from validated geometry packets. `verify_operand_bindings` checks explicit metric exclusions and rejects lifecycle notes for explicitly exclusive training requests. It retains its existing limited source-constraint status, with semantic entailment explicitly unverified.
- Added `recover_geometry_tables` in [kohaku_recovery.py](../../../wattbot/kohaku_recovery.py). It inspects at most two already-retrieved pages, prioritizing retrieved table-caption candidates for navigation, then checks geometry. Keywords do not certify table structure. Existing query generation and A retrieval remain unchanged.
- Extended [kohaku_production.py](../../../wattbot/kohaku_production.py): `table_geometry_adapter` defaults False and requires controlled A/source-bound operand verification. Recovery enforces existing packet, byte and request guards. At a full recovery cap it can replace only a newly retrieved empty `Page N` navigation marker for the exact adapted page; substantive A evidence and all preexisting packets remain intact. If the caps still fail, it rejects the addition.
- Added 42 deterministic tests in [test_table_geometry.py](../../../tests/test_table_geometry.py), plus [validate.py](./validate.py) for source/proof/preservation receipts.

## Geometry algorithm

Join original collinear horizontal PDF strokes, identify source-local top/header/body/bottom bands around the native proposal, and independently check proposed column boundaries against source ruling edges. Assign original PDF text lines by their span baselines and full horizontal containment. Keep complete original text, glyph spans, font flags and coordinates. Canonicalize multiline headers across consecutive source header bands. Share a merged parent only with an edge-aligned native region supported by the original partial-width rule; ambiguous parents or orphan body spans are explicit unresolved records and cannot produce a proof.

Caption and notes are contiguous local regions fenced by other tables, captions, intervening prose, horizontal bounds, font size and bounded vertical gaps. Caption detection does not extend the table boundary. Footnote definitions require a distinct small alphabetic marker at the table's left edge. An attached numeric suffix additionally requires a separate smaller raised superscript source span, an intact numeric span and exactly one definition inside that table's note region. No alphabetic suffix stripping or source-text rewriting occurs.

## Relevant implementation references

Only existing source was inspected. The local Docling `TableStructureModel.predict_tables` wrapper supplies the TableFormer pattern of table-bounded word/token geometry and source cell indices; existing TAGOP `table_tokenize` supplies explicit row/column-to-cell identities; FinQA `table_row_to_text` supplies navigation after verified binding. Existing PyMuPDF detector and source span/ruling APIs supply the runnable geometry. No standalone local TableFormer/PubTables/Table Transformer repository was available in the existing reference inventory. Multiline/merged-header canonicalization follows their structural pattern through the available source and adapter specification; no claim of executing their pretrained extractors is made. No cloning, GitHub authentication, dependency installation, model downloads or new RAG framework occurred. The real PDF succeeded with deterministic geometry, so a learned Docling fallback was unnecessary.

## Executed validation

```bash
OPENROUTER_API_KEY='' OPENAI_API_KEY='' MODELAPI_API_KEY='' MODEL_API_KEY='' ANTHROPIC_API_KEY='' HF_TOKEN='' HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 .venv/bin/python -m pytest -q tests/test_table_geometry.py
OPENROUTER_API_KEY='' OPENAI_API_KEY='' MODELAPI_API_KEY='' MODEL_API_KEY='' ANTHROPIC_API_KEY='' HF_TOKEN='' HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 .venv/bin/python -m pytest -q
.venv/bin/python outputs/research/round2e2_table_geometry_adapter/validate.py
```

The existing virtual-environment interpreter required execution outside the restricted filesystem view to resolve its original symlink. No environment or dependency changes were made. Final tests: 504 passed, zero failures, three existing scorer deprecation warnings. Editor diagnostics found no errors in the changed sources/tests.

All active experimental flags remain OFF. No paid inference, 317-question rerun, submission, reindex, baseline/checkpoint overwrite, protected-label parsing, Score.py modification or destructive Git operation occurred. SHA receipts are in [SOURCE_CHANGE_MANIFEST.json](./SOURCE_CHANGE_MANIFEST.json).
