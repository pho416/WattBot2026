import json,hashlib
from pathlib import Path
p=Path('outputs/research/local_context_ablation_20261128');x=json.loads((p/'POSITION_ONLY_RESULTS.json').read_text()); ledger=json.loads((p/'POSITION_ONLY_EXECUTION_LEDGER.json').read_text());s='''# Position-only native M1 diagnostic

Exposed-development diagnostic. Frozen full CP source blocks were permuted only within their original placement segments; no evidence was removed. No context-reduction claim or promotion follows. The prior 156-call position/truncation preparation is closed without dispatch or promotion, and evidence-preserving reduction remains unestablished. q004's historical regression remains unwaived.

| Question | Full context correct / 5; answers | Position-only correct / 3; answers | Full mean official score | Position mean official score | Citation F1 full / position |
|---|---|---|---:|---:|---:|
'''
for q,z in x['questions'].items():
 old=z['baseline'];new=z['position']; mean=lambda s:sum(s)/len(s);s+=f"| {q} | {sum(v['correct'] for v in old)}/5; "+', '.join(v['value'] for v in old)+f" | {sum(v['correct'] for v in new)}/3; "+', '.join(v['parsed']['answer_value'] for v in new)+f" | {mean([v['score'] for v in old]):.3f} | {mean([v['official_score'] for v in new]):.3f} | {mean([v['f1'] for v in old]):.3f} / {mean([v['citation_f1'] for v in new]):.3f} |\n"
s+='''
All 12 new responses parsed successfully, finished with `stop`, and produced citation F1 1.0. q029's three new answers cite li2025b and amazon2023, in place of the baseline's talukder2026 and amazon2023. Their explanations use U.S. electricity water consumption of approximately 3.1/3.14/3.142 L/kWh and AWS's 0.18 L/kWh, and score correct under the original scorer's numerical comparison. The 3.142 value is present in the U.S. Average table under EWIF; 3.14 and approximately 3.1 are also stated in prose. This is a newly observed outcome relative to these five saved native observations, not proof that ordering alone caused the change or that every interpretation is unambiguous.

For q052 and q183, the two source representations 2.9 and 2.907 appear in both conditions. Their observed score changes overlap the native distribution and cannot establish an ordering effect with three vs five observations. The new q183 1/3 correctness versus historical 3/5 is a possible regression; q004 remained 3/3 compared with 5/5 historical. q029 3/3 versus 0/5 is consistent with ordering sensitivity, but historical samples and new inference were not interleaved and serving variability cannot be excluded. q004's historical unwaived regression record is unchanged.

All requests passed canonical and wire SHA-256 verification, exact block-permutation integrity, fallback-disabled Wafer routing, and price-ceiling checks; provider metadata at dispatch showed `wafer/us`, context 1,048,576, and rates $0.036/M input and $0.50/M output. Three focused tests passed, covering evidence integrity, duplicate/uncertain-request handling, and cap stops. The per-request reservation was $0.041844736; actual costs were settled sequentially. There were no retries or unresolved new reservations.

'''
cost=float(x['cost_usd']);comm=float(x['committed_usd']);s+=f"12 settled calls: **${cost:.9f}**; cumulative committed **${comm:.9f}** of $0.245, including q057's $0.008842312 liability once; remaining ${.245-comm:.9f}. The retained first response showed 26,036 billed input and 290 billed output tokens, including 158 reasoning tokens. Later calls benefited from provider input caching.\n\n"
s+='Raw responses, provider IDs and usage are preserved in `POSITION_ONLY_EXECUTION_LEDGER.json`; parsed per-response scores and values are in `POSITION_ONLY_RESULTS.json`. SHA-256s:\n\n'
for f in ('POSITION_ONLY_EXECUTION_LEDGER.json','POSITION_ONLY_RESULTS.json','POSITION_ONLY_CANDIDATES.jsonl.gz','POSITION_ONLY_SCHEDULE.json'):s+=f"- `{f}`: `{hashlib.sha256((p/f).read_bytes()).hexdigest()}`\n"
(p/'POSITION_ONLY_RESULTS_REPORT.md').write_text(s)
