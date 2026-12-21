# Table-retrieval impact (BF versus BD)

The final prompt/evidence audit has 30 logical arm records. Non-empty `table_relations_visible` records: **0**. BF and BD final request hashes were identical for **10/10** questions (q435, q257, q360, q241, q073, q159, q519, q212, q296, q232). Those BF answers reused the exact BD response, so there were no separate BF generations.

The retrieval trace shows raw/structured table candidate audits for: q435 (raw 1, structured-candidate 1), q241 (raw 2, structured-candidate 2). Candidate detection is not the same as an authenticated relation entering the model-visible request. The live request records show zero table relations visible in every arm/question. Therefore table binding correctness and table retrieval coverage are **not evaluable from this run's final contexts**; no table benefit is demonstrated. The equal BD/BF scores are expected given byte-identical requests and must not be counted as independent generations.

No evidence supports enabling F on the basis of this evaluation. This report does not alter or reinterpret the frozen outputs.
