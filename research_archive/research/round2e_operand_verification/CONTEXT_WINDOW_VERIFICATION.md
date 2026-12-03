# Client prompt verification, not a claim of server delivery

[CONTEXT_RECEIPT.json](./CONTEXT_RECEIPT.json) reconstructs q222's fixed A context
using the actual unchanged source formatter and production request guard:

| Item | Verified value/status |
|---|---|
| Source prompt UTF-8 bytes |132895|
| Full serialized OpenRouter request bytes |149039|
| Guarded input-token upper bound |157231 = request bytes+8192 framing allowance|
| Output cap |8192 tokens|
| Configured context limit |1048576 tokens|
| Guarded total input+output |165423; below configured context limit|
| Maximum request size |512000bytes; request fits|
| A addition over shared original context |20551 prompt bytes;6 added packets|
| New verifier prompt addition |0 bytes on the same frozen request|
| Hypothetical conservative reservation |$0.010070778; not billed|
| Actual model input tokens |**UNKNOWN: no new model inference**|
| Server receipt/truncation |**NOT OBSERVED: no POST was made**|

The132895 bytes are rendered as the entire JSON source prompt in the message
content, then JSON-escaped within the outer request. They are not token counts.
The guard rejects over-budget bodies; it does not slice the source prompt. Gao's
original node ID, full table rows,1,247.61,50.5a, unit header and notes survive this
serialization. No local truncation is observed. This proves client-body inclusion,
**not** that the provider/model has received or used it.

Do not substitute Jina/tiktoken estimates or old B/C billed token counts for the
actual new A input count. The paid B/C prompts and contexts differ. Exact new
input/output/cache usage requires a separately authorized real response.

Historical provider metadata includes Wafer endpoints advertising1048576 context
tokens for the exact configured model. Current ModelLimit retains that ceiling
and enforced price/output/request caps. No live provider route/availability was
refetched here; routing is not silently fixed to an invented provider. Fresh
supported preflight is required before any later authorized inference. Nothing
here guarantees a future server will accept the request.

The missing correct proof is **not presently a demonstrated context-window loss**:
Gao is serialized but50.5a fails local numeric-source validation, and flat table
columns remain unresolved. Post-parse verification errors can add issue text to a
later prompt; existing whole-request bounds still apply, so retry context changes
must be measured separately rather than assumed zero.
