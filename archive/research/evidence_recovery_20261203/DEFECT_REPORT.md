# B evidence-flow defect report (zero paid calls; existing artifacts only)

Artifacts: outputs/submission_evirag_retrieval_20261202/worker_*/{predictions,requests}.jsonl (full B, 317 q, 622 answer calls),
outputs/research/abc_matched_20261202/B (exposed B), phase2 sl_run{,2} (A), submission_unified_20261202/{acceptance,retest} (C).

## Stages with no defect found
- Serialization: every admitted block is present in all 622 logged M1 bodies (median 134 KB, max 244 KB); no trimming.
- Stale metadata: role retrieval uses role queries as fresh P0 (profiles.stage17_builder_with_inputs); no historical ranking/source reuse.
  Assembly receipt staleness (q199) fixed in e7dfefd; no other stale field found in assemble.
- E5 (cp_tolerance.select_e5_vote): 301 STOP_QUORUM / 2 fallback; thousands-separator variants split clusters in 4 q (q530, q339, ...)
  but no decision changed.
- Verifier (apply_verifier): applied 0 times in full B. Layer 2: 42 calls; final refs differ from selected sample in 4 q.

## Defects
D1 cp_evirag_graph.select_passages (boost=admitted_texts, called from evirag_retrieval_regen.run line ~206): +100 for every supplemental
   block -> 325/410 graph passages forced; 16/41 graphs contain none of the question's own top-10 passages; forced blocks 83% requirement-irrelevant.
D2 cp_evirag_e5.run_evirag_answer_stage: graph render only replaces sample 2's addendum (41 calls); samples 1 and 3 never see it, and E5 quorum
   of 2 lets samples 1+3 outvote it (q038: graph 9.9 vs prod 7.37 -> 9.9 won only because sample 3 agreed).
D3 cp_evirag_graph.label_request / extraction: no question, entity, scope or measurement-role conditioning; atomic claims are stripped of their
   subject. 51 'contradicts' edges are mostly different entities/scopes, e.g. q070 "Transformer(big) 192 lbs" vs "model training ~1e5 kg";
   q224/q283 "The work is dated 2021" vs "...2019" (different works); q420 Base-case vs High-Efficiency scenario; q480 reasoning models vs
   largest models. CDA causes: operational 21, temporal 14, theoretical 8, population 6, methodological 2.
D4 repro/stage17/submit_pipeline.build_cached_v6_receipt_provider: receipts indexed by (document_id, page) only, although the A1-E0 prompt is
   question-conditioned -> a receipt made for one question is served to another. (Worked around by api_fresh in the non-frozen runner.)
D5 wattbot/cp_evidence_completion.verify_answer (not promoted): unscoped numeric match anywhere with magnitude conversions; brute-force
   arithmetic over <=60 numbers; inspects only M1-cited refs; categorical substring match.

## Earliest failure on exposed A/B/C disagreements
q011 C fails (samples wrong; A,B ok)        -> M1 misbinding in C, evidence present.
q045 gold 365: B ok; R emits range [365,1825] by quorum -> answer-form (range vs value) error in M1, not E5.
q103 consumption vs evaporation (A,B,R fail; C ok) -> measurement-role misbinding at M1; gold doc in context.
q291 span length ("reducing the scale" vs longer span) -> E5 picked the longer majority; format/span, not evidence.
q432, q441 -> all samples wrong with gold doc in context: M1 reasoning/span.
Over-citation q055/q201/q203/q424/q426 -> citation F1 loss; value correct.
No exposed failure traces to: evidence not retrieved, retrieved-but-discarded, verifier rejection, or attribution loss.
None of D1-D4 is the earliest failure of any exposed error; their effect is on graph-gated test questions only (5/41 sample divergences).
