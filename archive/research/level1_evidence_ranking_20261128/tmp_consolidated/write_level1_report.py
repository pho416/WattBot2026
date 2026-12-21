import json,hashlib,statistics,sqlite3
from pathlib import Path
P=Path('outputs/research/level1_evidence_ranking_20261128');b=json.loads((P/'SALIENCE_OFFLINE_59.json').read_text());j=json.loads((P/'JINA_PARTIAL_OFFLINE_59.json').read_text());bud=json.loads((P/'MATCHED_BUDGET.json').read_text());bt=json.loads((P/'SALIENCE_JINA_TOKEN_MOVEMENTS.json').read_text());jt=json.loads((P/'JINA_RANK_TOKEN_MOVEMENTS.json').read_text());status=json.loads((P/'JINA_RUN_STATUS.json').read_text());s='''# Level 1 within-region evidence ranking — offline report

Experimental, default-off, not wired to frozen CP. No paid calls. This revised study is not the previous 0/4,417 strict-attestation study. Scoring eligibility is separate from movement eligibility: salience and Jina receive exact final emitted block text, including protected blocks, with the original question. No pre-recovery chunk embeddings are reused. Similarity and lexical salience are not entailment or proof of answer utility.

## Predeclared rules and limitations

`PREREGISTRATION.json` was frozen before the offline results. Ordinary source-boundary-verified text may move experimentally without a semantic-dependency certificate. Whole attributed visual/recovery/closed blocks, table/figure/row/cell/markup and multi-line numeric-grid patterns, plus immediate neighbors in the same segment, are protected barriers. The numeric-grid guard was added during integrity checking, then the complete offline evaluation and matched preparation were regenerated. A stable descending score order applies only inside each contiguous movable run; ties retain original occurrence order. Protected blocks, segments, instructions, cue, original question, source tags and exact block bytes are unchanged. A missing/nonfinite score holds its entire run in place. This is **within-region ordering**, not unrestricted global sorting. Marker-based structure detection can miss an unmarked dependency; unchanged source-block bytes do not prove semantic independence.

Known structures within a detected emitted source block are scored as that entire exact block. For an already-authenticated multi-block atomic group the defined scoring text is exact contiguous concatenation in source order, and no member is moved separately; the saved artifacts do not provide authenticated multi-block groups, so no cross-tag grouping or group score is inferred here. The implementation includes an exact-concatenation helper for such groups; currently identified complex blocks remain protected.

## Full salience and partial Jina scoring

| Metric | Salience B, 59 questions | Jina C, partial snapshot |
|---|---:|---:|
| Detected final block occurrences | 4,417 | 4,417 |
| Scored occurrences | 4,417 / 4,417 | 3,123 / 4,417 |
| Experimentally movable occurrences | 880 | 880 |
| Movable occurrences with score | 880 / 880 | 762 / 880 |
| Protected occurrences | 3,537 | 3,537 |
| Actually reordered occurrences | 468 | 321 |
| Questions with changed order | 53 / 59 | 48 / 59 so far |
| Runs held because a score is missing | 0 | 71 |

Jina is incomplete: 1,293 occurrence scores were not computed, and one 19,650-token block exceeds the local 8,194-token model limit. No input was truncated or removed. The bounded CPU run was stopped after approximately 23 minutes when the remaining long blocks implied substantially more CPU time; the cache passed SQLite integrity check. GPU 3 had free memory on a non-destructive device query, but CUDA initialization failed outside the sandbox; GPU 2 was not reset or changed. This does not establish that every GPU is faulty. No GPU inference was performed. C's changed counts and rankings are provisional, not final; the missing-score rule leaves affected runs unchanged. Full Jina scoring requested by the study remains an explicit limitation.

Jina used the verified local v3 snapshot, text-matching adapter and exact final input text. The cache records exact UTF-8 content SHA-256 under a namespace bound to snapshot, weights, tokenizer/configuration, adapter and encoding options; run options and batch policy are recorded separately. There were no scoring errors in the completed batches. Three actual q029 final blocks scored identically on two in-process CPU runs; that is not cross-hardware determinism evidence. The existing tokenizer emitted its regex warning. Cache completeness and scoring eligibility are not determined from prior retrieval vectors.

Among 65,723 non-tied within-question pairs for which both salience and Jina were available in this partial snapshot, the ranking directions disagreed on 21,455 (32.6%); another 19,206 pairs had a tie. This partial sample overrepresents shorter blocks and is not a benchmark or final B-vs-C comparison. On salience, the mean score was 2.20 for blocks <200 characters, 3.35 for 200–999, 5.35 for 1,000–3,999 and 5.81 for >=4,000; lengths correlate with this lexical objective, but this descriptive association is not proof of relevance or a length-correction rule.

Salience preserved the exact multiset of source-tag blocks and placement segments on 59/59 requests, with no lost/duplicated blocks, unchanged question/instructions/cue, unchanged wire size on 59/59 and maximum wire size 230,979 bytes. Two offline ordering replays matched. Full B analysis took about 11 seconds including offline data processing, excluding Jina inference; timings are hardware-dependent. Salience moved 468 occurrences, all within the main context; no explicitly labeled recovery block moved or was crossed. Ordinary-block upstream provenance is often unknown, so cross-component movement cannot be fully attributed. Jina's partial snapshot moved 321, also all in the main context; protected occurrences did not move.

Token positions are local Jina-tokenizer offsets on the complete user message, not native M1 token offsets. For moved occurrences, salience median absolute displacement was 188 proxy tokens (maximum 2,774); partial Jina median 149 (maximum 1,142). The tokenizer warning applies; these are descriptive offsets, not latency or attention measurements.

| Retrospective QID | Salience scored / blocks | Movable / protected | B moved | Partial C scored / blocks | C moved | C unscored runs |
|---|---:|---:|---:|---:|---:|---:|
'''
for q in ('q029','q052','q183','q004'):
 a=next(x for x in b['questions'] if x['question_id']==q);c=next(x for x in j['questions'] if x['question_id']==q);r=a['report'];n=r['eligible']+r['protected'];s+=f"| {q} | {r['scorable']} / {n} | {r['eligible']} / {r['protected']} | {r['reordered_occurrences']} | {c['score_count']} / {n} | {c['reordered']} | {c['unscored_regions']} |\n"
s+='''
These QIDs and known prior outcomes did not determine scoring or ordering rules. Their exact before/after source-block positions and hashes are in the offline JSON; no answer was generated and no official-score change is claimed. q004's historical regression remains unwaived.

## Chosen matched native-M1 screening

The preregistered integrity/coverage gate is met by B: >10 changed questions and complete salience scores. B is the lower-overhead choice under the frozen selection rule; this choice does **not** assert that salience will outperform Jina or that either improves reasoning. C remains incomplete and is not a selected challenger.

The ten exposed questions are q004, q009, q025, q029, q052, q061, q104, q112, q150 and q183, covering the mandatory guards, numeric and multi-document work, text/citation, a visual control and both genuine-NA cases. Three counterbalanced interleaved rounds are frozen. q112's A and B bodies are identical after safety guards; each round uses one shared response, so it cannot measure an ordering effect. The schedule therefore has **57 physical calls** for 60 logical arm observations. There are no paid calls in preparation.

`MATCHED_REQUESTS_10Q.jsonl.gz` contains 20 logical bodies with full canonical and exact-wire hashes; `MATCHED_SCHEDULE.json` contains each ordered physical request and identity. `MATCHED_GATES.json` freezes score, citation, NA and control-regression criteria. Track individual paired outcomes, physical calls, billed input/output/reasoning tokens, early-stop behavior where applicable, latency and cost. This initial native-M1 screen does not evaluate E5; promotion would require a separately authorized evaluation of the unchanged exact Adaptive E5 policy, including actual early stopping, physical calls and total cost.

The 57-call estimate is **$0.081814836**, or **$0.089996320 with 10% buffer**, based on historical billed input/output token means including reasoning without assuming a cache discount. Forecast sequential peak is $0.207324700 already committed + $0.041844736 one conservative reservation + $0.089996320 buffered estimate = **$0.339165756**. The committed amount includes q057's $0.008842312 unresolved liability once; the previous $0.275 cap does not authorize the proposed screen. Before any dispatch, revalidate provider routing/pricing, actual request and context limits; settle sequentially, preserve uncertain liabilities, stop before the next reservation breaches a newly authorized cap and do not retry automatically.

## Integrity and artifacts

72 focused tests passed across Level 1 ordering, strict constrained ordering, observer, assembly, lineage and Stage17 integration. Tests cover default-off parity, exact evidence/source multiplicity, protected regions, instruction segments, attributed visual markers, numeric grids, stable ties, missing/nonfinite scores, duplicate occurrences, authenticated atomic-group text helper and matched request hashes. No runtime integration or promotion occurred. `PREREGISTRATION.json`, exact score identities, token-offset files, partial Jina scoring/cache status, 59-question results, policy code and matched artifacts remain alongside this report. Frozen CP, exact E5, q004's record and q057's liability are unchanged. No Stage 19 access.
'''
(P/'LEVEL1_OFFLINE_REPORT.md').write_text(s)
files=['PREREGISTRATION.json','SALIENCE_OFFLINE_59.json','SALIENCE_SCORE_IDENTITIES.json','JINA_PARTIAL_OFFLINE_59.json','JINA_RUN_OPTIONS.json','JINA_RUN_STATUS.json','MATCHED_REQUESTS_10Q.jsonl.gz','MATCHED_SCHEDULE.json','MATCHED_BUDGET.json','MATCHED_GATES.json'];(P/'FREEZE_HASHES.json').write_text(json.dumps({f:hashlib.sha256((P/f).read_bytes()).hexdigest() for f in files},indent=2)+'\n')
