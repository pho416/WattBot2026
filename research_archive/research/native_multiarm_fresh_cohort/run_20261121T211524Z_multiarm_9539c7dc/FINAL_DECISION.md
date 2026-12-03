# Final decision: RETAIN_D_P_AS_EXPERIMENTAL

Best measured official score on this 12-question development cohort: D_P (0.716667). A_native scored 0.683333. This small cohort is exploratory; no challenger is promoted automatically. F/G table benefits are evaluable only where a verified relation appears in the final prompt.

## Final measured comparison

This is a 12-question exploratory development evaluation, not a leaderboard result or a generalization claim. D_P and F_P tie for the highest Official Score at `0.716667` (8/12 correct; Citation F1 `0.8333`), compared with A_native `0.683333` (8/12; `0.6667`). D_P/F_P therefore improved citation and official-score components without increasing answer accuracy, and introduced two incorrect nonblank answers. E_P/G_P scored `0.637500` (7/12; Citation F1 `0.7500`) and regressed against A.

D_P is retained only as an experimental candidate for possible independent confirmation. F_P adds authenticated table relations in two questions but ties D_P exactly on all measured predictions; no table-related answer benefit was observed. E_P/G_P are not preferred. Canonical A_native remains the production baseline, and no configuration is promoted.

The 40 unique answer requests (12 planner requests) cost `$0.029573588` in total for this run. Twenty of 60 arm-question output slots reused byte-identical requests and responses. All 52 physical requests completed, with no failed or unresolved run reservations. The shared budget retained `$0.748430039` working headroom after the run; historical timeout liabilities remained preserved in the shared ledger.
