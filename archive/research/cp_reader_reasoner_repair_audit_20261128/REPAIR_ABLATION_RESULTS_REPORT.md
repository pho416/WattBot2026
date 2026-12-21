# Repair-only Reader–Reasoner ablation results

Six repaired Reasoner requests completed sequentially under the separate $0.05 cap. Actual cost: $0.003315996. No Reader was rerun and the earlier 12-question pilot and its failed gates remain unchanged. Every answer below is from the repair-only experiment. Frozen CP and the separate q057 reservation remain unchanged.

| Question | Native correct / n | Native mean score | Repaired answer | Scorer correct | Repaired score |
|---|---:|---:|---|---|---:|
| q009 | 0/4 | 0.050 | [117,129] | no | 0.050 |
| q029 | 0/4 | 0.117 | 10 | no | 0.117 |
| q176 | 1/3 | 0.500 | public oversight and market responses | no | 0.250 |
| q004 | 4/4 | 1.000 | 40 | yes | 1.000 |
| q112 | 3/3 | 1.000 | is_blank | yes | 1.000 |
| q252 | 2/3 | 0.617 | is_blank | no | 0.050 |

The six-question equal-weight native mean score was 0.5472; repaired mean was 0.4111 (difference -0.1361). This selected subset is not a rerun of the full pilot and the difference is descriptive. All six repaired answers had already occurred in the native exact-body distributions, so there were no new answer recoveries.

q009 used the 1.29-GWh GPT-3 estimate and 10,000–11,000 kWh household range; its broad `[117,129]` answer and citations had occurred in native samples and scored wrong. q029 used the 1.8-L/kWh figure excluding hydroelectricity and AWS 0.18, yielding 10, as every observed native response did. q176 cited the correct evidence but returned only the downstream consequence, an already-observed scorer-wrong phrasing. q004 returned 40 and q112 correctly abstained; q004’s historical regression remains unwaived. q252 abstained because the source does not clearly establish the particular 2024 population average, a scorer-defined false abstention already present among native responses; that scope concern should not be dismissed as scientifically baseless.

The seven repaired formatting mismatches were mapped back to original source characters without deleting any observations. This did not repair the note-quality risks documented in `REPAIR_AND_SEMANTIC_READER_AUDIT.md`: in particular the q009 GPT-4 antecedent omission, q029 omitted hydropower qualification, q004 headerless tables, and q252 server/GPU scope. The ablation does not test a semantic Reader or justify a selector, router, new prompt, promotion, or Stage 19.
