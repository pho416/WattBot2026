# q203 request-size diagnosis and amendment

The exact current A request was rebuilt from the frozen q203 question, authenticated archived planner output, real local retrieval, current canonical native renderer, and the same JSON encoder used by `wattbot.llm_io.request_json`. No provider request was sent for this reconstruction.

- Actual serialized UTF-8 transport body: **130,108 bytes**.
- System message: 550 bytes.
- User message: 125,174 bytes, of which the evidence context is 123,986 bytes.
- Evidence text: 122,129 bytes; source/citation headers: 1,512 bytes; separators: 345 bytes.
- JSON/SDK transport overhead over the two message strings: 4,384 bytes.
- The old application guard's `ensure_ascii=False` body measurement was 128,681 bytes; the actual transport encoder escapes non-ASCII and emits 130,108 bytes.
- Retrieved context contains 70 snippets from 14 source documents. No evidence was truncated or dropped.

The 128,000-byte ceiling was an internal `WaferLimit` application bound. The inspected outgoing transport had no corresponding payload cap, and the reviewed OpenRouter model/route metadata reports a 1,048,576-token context and 943,718 maximum completion tokens. The reviewed official chat API documentation did not publish a request-body byte maximum. This is not evidence that the provider accepts arbitrary request sizes; it establishes that the specific 128 KB rejection came from WattBot's guard, not a documented provider cap.

No compatible local DeepSeek V4 tokenizer was available. Exact input tokens are therefore **unknown**. The preflight reservation uses 138,300 as the runner's conservative byte-plus-8,192 accounting bound and 4,096 maximum output tokens, for 142,396 reservation-bound units total. This is not represented as an exact token count.

The append-only correction raises only the internal serialized-request guard from 128,000 to 160,000 bytes. The exact q203 request fits with 29,892 bytes of margin. Independent context validation remains active; prompts, evidence, question, model, generation parameters, citation mapping, scorer, cohort, request ceiling, and spend caps are unchanged. The amended run forecast is $0.506357760 worst case against the existing $0.55 working cap, $0.60 run hard cap, and separate user authorization of $1.00. The 60 physical-request cap is unchanged.

Protocol SHA-256: `c864d4708a931616c70d8b715472e8b2a6af30b30bd78b3cd03d5a7d354aab24` → `bf858e60118ee56857713ab46d74aa2ea5c535062e22c53659245cad106508a0`.

See `PROTOCOL_REVISION_*.json`, `PROTOCOL_BEFORE_REQUEST_BOUND.json`, and `Q203_REQUEST_SIZE_DIAGNOSIS.json` for hash-linked details. No labels were read.
