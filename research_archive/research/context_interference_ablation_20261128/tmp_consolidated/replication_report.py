from pathlib import Path
import json,hashlib
P=Path('outputs/research/unified_evidence_organization_20261128');R=json.loads((P/'INTERLEAVED_POSITION_RESULTS.json').read_text());ss=R['samples'];L=json.loads((P/'INTERLEAVED_POSITION_EXECUTION_LEDGER.json').read_text());mean=lambda xs:sum(xs)/len(xs);s='''# Interleaved position-only replication — exposed development

24/24 authorized calls completed on pinned wafer/us; no retries, uncertain requests or additional paid calls. Every paired arm used the frozen CP evidence, model and output contract; P changes only the predeclared within-segment block order. Source block identity, wire/canonical hashes and schedule were verified; the original Score.py F1 metric and unchanged citation grounding were used. This is a single-sample native M1 experiment, not an Adaptive E5 comparison, and the selected permutation is not a deployable question-independent policy.

| QID | Original values; accuracy | Reordered values; accuracy | Citation F1 original → reordered | Mean official score original → reordered | Paired answer outcomes (P vs A) |
|---|---|---|---|---|---|
'''
for q in ('q052','q029','q183','q004'):
 A=sorted([x for x in ss if x['question_id']==q and x['arm']=='A'],key=lambda x:x['replicate']);B=sorted([x for x in ss if x['question_id']==q and x['arm']=='P'],key=lambda x:x['replicate']);wins=sum(y['correct'] and not x['correct'] for x,y in zip(A,B));loss=sum(x['correct'] and not y['correct'] for x,y in zip(A,B));ties=3-wins-loss
 f=lambda x:', '.join(z['answer_value'] for z in x);s+=f"| {q} | {f(A)}; {sum(x['correct'] for x in A)}/3 | {f(B)}; {sum(x['correct'] for x in B)}/3 | {mean([x['citation_f1'] for x in A]):.3f} → {mean([x['citation_f1'] for x in B]):.3f} | {mean([x['score'] for x in A]):.3f} → {mean([x['score'] for x in B]):.3f} | {wins} wins, {loss} losses, {ties} ties |\n"
s+='''
For q029, A produced 10 with `talukder2026, amazon2023` in all three rounds; P produced 17.46, 17.2, 17.46 with `li2025b, amazon2023`. P improves both answer accuracy and gold-reference F1 in all three fresh pairs, replicating the earlier 3/3 P observations. The U.S. electricity and global AWS scopes and hydro-exclusion alternatives remain scientifically relevant; F1 is scorer agreement, not a semantic entailment test.

For q052 both arms returned 2.9 on all three calls, while earlier native observations included 2.907. For q183, both arms produced two 2.907 answers and one 2.9, with one answer win and one loss in opposite pairs; both values correspond to reported table/prose precision and do not prove scientific invalidity. q004 changed from A `40, 40, 40.1` to P `40, 40, 40`: P scored one answer win, but its citation F1 decreased in all three calls because it added Patterson twice and Luccioni2023 once. These extra citations may provide support to portions of the reasoning; gold-reference disagreement alone does not prove they are semantically unsupported. The historical q004 regression remains unwaived.

The fresh interleaved study strengthens the observation of ordering sensitivity for q029. It does not establish generality, eliminate model/provider stochasticity or identify the responsible position: only three pairs per question and one fixed permutation were evaluated on an exposed diagnostic cohort. No ordering promotion is justified. All 24 responses parsed and finished normally; no false abstentions were observed.

'''
cost=float(R['paid_cost_usd']);comm=float(R['committed_usd']);s+=f"Paid cost **${cost:.9f}**, total cumulative committed **${comm:.9f}** under the $0.275 hard cap; remaining **${.275-comm:.9f}**, including q057's $0.008842312 unresolved historical reservation exactly once. Endpoint revalidation showed Wafer/us, no fallback, $0.036/M input and $0.50/M output; per-request safety reservation $0.041844736. Actual provider costs include cache discounts where reported.\n\n"
s+='The separate `LIVE_METADATA_LOGGING_PROPOSAL.md` documents what live snippet, rank, C2, recovery and visual structures expose before serialization and the limits on final-wire joins. Proposed optional sidecar logging would capture only existing authenticated metadata at the actual emission boundary and must prove off/on wire and retrieval equivalence. No logger was implemented.\n\n'
s+='Artifact SHA-256:\n\n'
for f in ['INTERLEAVED_POSITION_EXECUTION_LEDGER.json','INTERLEAVED_POSITION_RESULTS.json','LIVE_METADATA_LOGGING_PROPOSAL.md']:s+=f"- `{f}`: `{hashlib.sha256((P/f).read_bytes()).hexdigest()}`\n"
(P/'INTERLEAVED_REPLICATION_REPORT.md').write_text(s)
