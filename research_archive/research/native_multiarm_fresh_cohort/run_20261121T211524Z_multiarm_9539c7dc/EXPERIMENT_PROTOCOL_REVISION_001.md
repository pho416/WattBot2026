# Experiment protocol revision 001

- Run: `run_20261121T211524Z_multiarm_9539c7dc`
- Frozen cohort manifest SHA-256: `a4837527cc2d59fc948ecce7a4ffe8cd3fe7fe1739e68714d6f00767a800fd67`
- Prior protocol SHA-256 (preserved): `fdd7b3201e9311eba3e4723ffe44d30076025016fb0a6fc7e13326f328560a7a`
- Revised protocol SHA-256: `b27dca3aa391dd831f3fba5b9f415dd87a94b92c0f840d62d473d2298a683edd`
- Questions and order: unchanged.
- Arms, prompts, model/provider, retrieval logic, answer schema and scorer: unchanged.
- Change: serialized request guard only, 120,000 ? 200,000 bytes, because exact A_native baseline context exceeded the prior guard. A_native remains unmodified; P arms continue preserving the full baseline and retain the same 20,000-byte supplemental budget.
- Planner limit remains 120,000 bytes; all 12 shared planner calls are already complete and authenticated.
- Worst-case full schedule at frozen ceilings: `$0.8526336` (12 planners at their original bound + 60 answers at revised bound), below the new $1 cap.
- Remaining worst-case answer exposure now that planner calls are complete: `$0.7720320`.
- Last verified shared headroom: `$0.777592023`; the remaining answer reserve fits with `$0.005560423` margin. This will be rechecked before dispatch.
- Provider route price ceilings remain input `$0.05/M`, output `$0.60/M`; verified Wafer endpoint was `$0.036/M` and `$0.50/M`.
- No native answer request had been dispatched when this revision was frozen.
