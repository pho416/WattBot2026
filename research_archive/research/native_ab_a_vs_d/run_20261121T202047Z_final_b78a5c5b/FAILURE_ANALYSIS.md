# Paired outcome analysis

A and D had the same 5/9 scorer-correct answers and identical correctness status on all nine questions. The official score favored A by 0.003810; macro Citation F1 favored A by 0.019048.

- **q016:** both returned `Scope 2`; D cited two documents where A cited four. Correctness stayed the same and citation F1 fell from 0.571 to 0.400.
- **q506:** A returned `system-level measurement`; D abstained. Neither matched the scorer label. This shifts the error from an incorrect nonblank to a false abstention; one run cannot establish why the added context changed generation.
- **q440:** A abstained; D answered `increased water consumption required for cooling`. The D citation matched the scorer's document set better, but the answer remained scorer-incorrect. This is not an answer-accuracy gain.
- **q446, q066, q407, q423, q467, q393:** answer strings and scorer-correctness statuses were unchanged.

The generated contexts passed authenticated document/source validation. The prompt audit found 0 system-prompt mismatches, 0 baseline node losses, and maximum serialized request size 325,588/512,000 bytes. D's input tokens were 533,063 versus 311,998 for A (+221,065, 70.9%). D therefore increased context consumption without improving measured answer accuracy or citations.

Source identity and citation-to-retrieved-document provenance passed. No separate claim-level source review was performed, so label correctness and valid document IDs are not treated as proof of scientific support. Single-generation paired changes do not establish causality.
