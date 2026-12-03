# Wafer routing compatibility audit

**Stopped at the user's request; no further dispatch.** The authorized pinned run had already begun: 15 requests completed, with $0.017293024 settled. A sixteenth request, shared by q057 backbone and CP, was interrupted while awaiting its response. Its outcome and cost are unknown; $0.008842312 remains reserved and the request must not be retried under the no-retries instruction. No paid calls were made during this audit. Using a historical q057 response would not resolve this outstanding financial commitment.

## Model-visible identity versus routing identity

For all 120 matched cells, a direct structural comparison of the frozen historical and pinned request bodies confirms exact equality after excluding only `provider`. That comparison includes the messages and evidence, requested model ID `deepseek/deepseek-v4.1-flash-1017`, temperature 0, 8192 maximum output tokens, medium reasoning effort, stream setting, and usage setting. The new provider options (`only: wafer/us`, no fallback, max-price controls) are routing metadata and change the serialized request SHA-256; they do not alter the submitted model-visible messages or requested inference settings.

A provider metadata change can nevertheless select a different endpoint or backend. Historical response records generally record the provider name `Wafer`, not a Wafer endpoint tag, backend revision, actual server-side parameter handling, or returned model revision. Thus the historical responses have the same requested model version and model-visible request, but exact endpoint/version equivalence is not established. The user-visible provider name alone is not endpoint attestation.

The current model endpoint metadata distinguishes `wafer/us` ($0.036/M input, $0.50/M output; $0.01/M cache reads) and `wafer/mxfp4` ($0.066/M input, $0.50/M output; $0.0065/M cache reads). Some stored factorial records include detailed input usage and cost. When their charges exactly fit one rate schedule and exclude the other, that is evidence consistent with that pricing schedule, not proof of endpoint or backend identity: routing and prices could have differed when generated. Many older records lack the needed cost breakdown. Detailed source paths, hashes, settings, and per-record pricing checks are in `WAFER_ROUTING_COMPATIBILITY_AUDIT.json`.

## Minimum request and budget scenarios

The comparison contains 99 unique pinned request bodies, including 15 completed in this interrupted run. The table treats $0.017293024 settled plus the entire $0.008842312 unresolved reservation as committed. Estimated sequential peak is the largest committed/prior estimated settled amount plus the next byte-envelope reservation; estimated output usage is 450 tokens and input usage is wire bytes/3.8. These are estimates, not spending ceilings. No retries, provider cache discount or request fees are included. The reservation total is a conditional sum, not an expected bill.

| Reuse rule | Existing unique responses used | Fresh requests still needed | Unresolved response needed | Estimated additional actual | Estimated sequential peak, including current commitments | Sum of new reservations |
|---|---:|---:|---:|---:|---:|---:|
| **Behavioral match: historical provider reported Wafer, exact submitted model-visible body/settings** | 72 | **27** | 0 | $0.038325204 | $0.074532324 | $0.235135044 |
| Rate evidence consistent with current wafer/us schedule | 23 | 75 | 1 | $0.106874172 | $0.141451248 | $0.654730968 |
| Pinned or endpoint-attested only | 15 | 83 | 1 | $0.118416312 | $0.152993388 | $0.725109464 |

The 27-request scenario is the minimum based on accepting reported-Wafer behavioral compatibility, not a verified wafer/us endpoint match. It uses an existing reported-Wafer q057 response rather than retrying the interrupted request. It reuses selected development screening responses; the prior predeclared sensitivity excluding affected questions must be reported, and all cases remain exposed development data. The rate-consistency scenario is stronger evidence, still not endpoint attestation. The strict scenario cannot complete without reconciling the interrupted q057 response or explicitly changing the no-retries constraint; it does not assume that request was free or did not execute.

Existing request hashes are intentionally different from pinned hashes, so these legacy responses may only be reused as a documented experimental-compatibility choice, never as exact pinned-body cache hits. The previously stated conclusion that all routing-only changes necessarily make responses experimentally incompatible was too strong; what is missing is endpoint/backend verification. No scenario changes CP evidence, the four accepted displacement exceptions, or the q004 unwaived guard. No zero-touch exposure or Stage 19.
