# Binding experiment (2026-12-03): representation arms on fixed M1 contexts. Nothing uploaded; frozen candidates untouched.
Arms: one temperature-0 sample each on the logged M1 body; same parse/grounding; no E5/verifier/Layer 2. Bfinal = existing final after E5
(B for B contexts, production finals for q029/q052/q221/q293). G0 frozen as evaluated on the diagnosis set (no selection tuning).
Results: RESULTS.json (eval.py); Qwen replay: QWEN_REPLAY_GRADES.json + m1_model_compare_20261203/arms/qwen_{N,G0,T1}.jsonl.

| set | Bfinal | P | N | G0 | value Bfinal/N/G0 |
|---|---|---|---|---|---|
| diagnosis (10) | 0.625 | 0.465 | 0.465 | 0.625 | 5/3/5 |
| controls (14) | 0.971 | 0.974 | 0.976 | 0.982 | 14/14/14 |
| controls ungated (8) | 0.958 | 0.963 | 0.971 | 0.968 | 8/8/8 |
| all ungated (15) | 0.728 | 0.680 | 0.684 | 0.733 | 10/9/10 |

G0 vs Bfinal: 0 value changes in 24; citation-only wins q055, q203, loss q424. G0 vs N: diag wins q045, q029, q052, loss q293; controls win q083, loss q424.
Qwen3.8 Flash replay (8 diagnosis q): q029 = 10 under N, G0 and T1 (same distractor as DeepSeek). G0 6/8, T1 3/8.
Conclusion: G0 reproduces B's E5-vote corrections in one sample but gives no value gain over final B; not deployed beyond the gate.
