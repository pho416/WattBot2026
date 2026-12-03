# Full Development Evaluation plan

## Eligible question accounting

The frozen residual parent pool contains 41 eligible IDs before this run. This run consumed 10 (`q435, q257, q360, q241, q073, q159, q519, q212, q296, q232`), leaving **31 eligible IDs** outside this run by arithmetic, subject to rechecking disjointness against all intervening experiment manifests before freezing a new cohort. Fourteen of those are the unselected members of the frozen 24-question parent; the other 17 are residual eligible pool members not in that staged parent cohort. Previously exposed/paid cohorts remain excluded. Do not read labels for newly selected questions before prediction freeze.

## Recommended comparison

Compare B against BD, with the same Stage 9 prompt, model, planner, scorer and paired question order. Do not include BF unless a pre-generation offline audit shows verified table relations actually enter a final request for at least one eligible question; otherwise table benefit remains not evaluable and would add cost without treatment difference. Freeze cohort and protocol before calls. Keep candidate B unchanged.

## Planning bounds

At the frozen ceilings in `protocol.json` (input $0.038/M tokens, output $0.50/M, max completion 4096), conservative answer reservation is computed per actual serialized request, not from bytes as token counts. The exact safe question count must be recomputed from current SharedBudget, RunBudget, live route pricing, question-specific serialized requests and planner requirements. Under a simple 2 answers + 1 planner per question schedule, use the existing reserve formula and no-dedup worst case. The prior run's $0.55 allocation is not an authorization for the next task; obtain a new run-specific cap and provider-call approval.

## Checks and analysis

Before dispatch: verify cohort disjointness and label isolation; source/index/model identities; route and pricing; exact request/token bounds; table relations visible; shared headroom including outstanding liabilities; single writer; scorer hash; no retries/fallback/proof. Reserve worst-case cost before each physical request. Freeze all predictions and hashes before labels. Score only with unchanged `Score.py`; report paired correctness, citation metrics, official rows, false abstentions, incorrect nonblank answers, tokens, charges, and context differences. Stop on ambiguous billing or transport failure.
