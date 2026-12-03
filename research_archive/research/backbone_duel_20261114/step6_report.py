"""Record post-freeze mechanism judgments without changing any prediction/score."""
import json
from pathlib import Path
import sys
ROOT=Path('E:/WattBot2026');sys.path.insert(0,str(ROOT))
from wattbot.common import file_hash
from wattbot.storage import save
OUT=ROOT/'outputs/research/backbone_duel_20261114';RUN=OUT/'confirmation'

# Order: repaired WattBot, PaperQA2, KohakuRAG. Gold-set citation disagreement
# is not automatically scientific irrelevance or fabricated evidence.
FINDINGS={
'q154':[
('success','Exact active/idle source phrase and citation.'),
('success','Native gathering finds the exact idle-period statement; aliases bind to one original paper.'),
('citation_attribution','Correct idle answer; an extra document lowers gold-set citation precision.')],
'q432':[
('answer_format_adapter','Correct two model names are exported as a prose phrase, while the official contract requires a collection.'),
('answer_format_adapter','Correct two model names survive gathering and synthesis; the formatter exports prose rather than the required pair.'),
('answer_format_adapter','Raw native answer names GPT-4 and Claude-3.5 but answer_value is is_blank. The contradictory unit-sentinel/value output is generated upstream, despite the neutral contract.')],
'q279':[
('success','Direct Luccioni statement contradicts the proposition.'),
('incomplete_evidence;reasoning_error;citation_attribution','Correct Boolean value is reached without the gold paper in gathered evidence. The answer explicitly admits no relative-variance comparison is supplied, then treats lack of support as False. This is not established entailment.'),
('success','Original Luccioni comparison explicitly supports False.')],
'q201':[
('answer_format_adapter;unit_binding','Correct document is supplied; the proof verifier rejects the proposed table unit binding.'),
('answer_format_adapter;citation_attribution','Native synthesis states the correct 8930 for 405B, but the formatter emits 8,930, which the unchanged official numeric parser does not accept. It cites a real secondary table outside the gold Gao set.'),
('wrong_operands_units_scope','Uses the Llama family 11390 value for a question about the individual 405B model, although Gao is among supplied documents.')],
'q274':[
('answer_format_adapter;unit_binding','Gold document is supplied; strict source-value/unit adjacency rejects the proof.'),
('success','Gathering distinguishes the 0.3 floor from a particular BERT measurement of 0.70.'),
('success','Original context supplies the 0.3 floor; generation distinguishes it from 0.70.')],
'q083':[
('answer_format_adapter;unit_binding','Both gold documents are supplied; source-unit binding prevents a verified ratio.'),
('incomplete_evidence;wall_clock_timeout;genuine_abstention','Final gathered evidence omits the 6.1B training operand. Repeated gathering injects speculative 103 MWh/OLMo assumptions into queries but does not ground the operand. A recorded 500-second timeout produces the genuine native fallback abstention.'),
('answer_format_adapter;citation_attribution','Both operands are present and prose calculation is about 12.4. The generated value is the manufactured point range [12.4,12.4], which the official range contract rejects. A secondary GPT-3 citation replaces the gold Patterson citation.')],
'q058':[
('answer_format_adapter;unit_binding','Both water operands are supplied; source-unit adjacency fails verification.'),
('success','Uses indirect nearly 800 billion liters divided by direct 66 billion liters.'),
('success','Uses the same scoped indirect/direct operands and approximately 12 multiplier.')],
'q465':[
('answer_format_adapter;unit_binding','Correct H20 table is supplied; the generated source-unit string does not pass the exact table unit contract.'),
('success','Gathered original table preserves H20 and $4.63/hr.'),
('success','Native table/parent context supplies H20 $4.63/hr.')],
'q257':[
('success','Printed caption and body statement supply 28.5%; no pixels are estimated.'),
('success','Native caption/body contexts supply 28.5% and the period.'),
('success','Native paragraph/caption supplies 28.5%.')],
'q482':[
('incomplete_evidence;genuine_abstention','Final evidence provides 30000 GPU hours but not the GPU count; genuine operand insufficiency.'),
('incomplete_evidence;wall_clock_timeout;genuine_abstention','Shen is searched but final selected excerpt contains training data, not GPU hours/count. Repeated searches/resets end in a separately recorded 500-second timeout and native fallback abstention.'),
('retrieval_failure;incomplete_evidence;genuine_abstention','Shen is absent from supplied native context; no grounded JetMoE GPU count is available.')],
'q518':[
('answer_format_adapter;table_coordinate','Both gold documents are supplied; selected numeric value is not in the referenced cell.'),
('incomplete_evidence;wrong_operands_units_scope;reasoning_error','Dodge training operand is missing from final contexts. Synthesis substitutes BLOOMz own training/cost-parity baseline and even states 51686/1e-4 is 5.17e8 while exporting 5.9257e8.'),
('wrong_operands_units_scope','Both requested source operands are present, including 103593 kWh and 1e-4 kWh/inference. Generation copies the table cost-parity count for a different training-plus-finetuning baseline instead of computing the requested quotient.')],
'q214':[
('answer_format_adapter;unit_binding','Both gold documents are supplied; unit adjacency blocks the proposed proof.'),
('incomplete_evidence;wrong_operands_units_scope','Uses single-model 8930/552 despite explicitly recognizing that the question asks about the family. This is wrong-scope operand selection, not a division mistake.'),
('citation_attribution','Correct family 11390/550 ratio about 20.7; citations omit one gold document despite its presence in supplied context.')],
'q342':[
('success','Exact original sampled 88 models statement.'),
('success;operational_retry','Real agent gathers and cites the 88-model sentence. Earlier request-bound and pre-connection socket errors remain preserved and charged/settled separately.'),
('incomplete_evidence;genuine_abstention','Luccioni document is present but supplied paragraph says small sample without the count. The needed within-document passage was not supplied.')],
'q055':[
('answer_format_adapter','Semantically correct phrase includes the extra word stages, which the unchanged exact categorical scorer rejects.'),
('answer_format_adapter;citation_attribution','Semantically correct prompt prefill/autoregressive decoding is paraphrased rather than the canonical source phrase; an additional framework citation lowers gold-set precision.'),
('answer_format_adapter','Semantically correct prefill, decode lacks the source conjunction expected by exact categorical scoring.')],
'q576':[
('answer_format_adapter;unit_binding','All gold documents are supplied; strict numeric-unit binding prevents the Boolean proof.'),
('citation_attribution','Correct scoped 0.42/0.30 about 1.4 comparison contradicts 60-70x; two of three gold documents are cited.'),
('citation_attribution','Same correct comparison; two of three gold documents are cited, though all three are supplied.')],
'q435':[
('answer_format_adapter;table_coordinate','Correct source table is supplied; full-row quote/cell conformance fails.'),
('success','Correct long-o3 versus short-GPT-4o scope and approximately 93 multiplier.'),
('success','Correct 39.223/0.42 calculation and requested scope.')],
'q220':[
('incomplete_evidence;scope_ambiguity;genuine_abstention','Retrieval ranks include both gold papers, but final packets omit Li. The model declines to choose among authentic differently scoped national water factors.'),
('retrieval_failure;wrong_operands_units_scope','Uses an Americas hyperscaler proxy 0.38 plus a different national estimate 4.35. Neither intended gold document is gathered. Arithmetic is correct for those operands, but provider and source scope differ.'),
('incomplete_evidence;wrong_operands_units_scope','Amazon on-site operand is missing. Generation exports an indirect-only [4.35,4.52] range without the requested on-site addition. Authentic alternate estimates and an underspecified provider/year make intended-source ambiguity a separate limitation.')],
'q160':[
('answer_format_adapter;unit_binding','Correct source table is supplied; source-unit binding fails verification.'),
('success','Direct reported percentage 122 is preserved.'),
('success','Uses the table reported 122%; does not replace it with a ratio of rounded cost columns.')],
}

def build():
    evidence=json.loads((RUN/'mechanism_evidence.json').read_text())
    order=['repaired_wattbot','paperqa_source_native','kohaku_source_native']
    for q in evidence['questions']:
        for candidate,(categories,explanation) in zip(order,FINDINGS[q['question']['id']]):
            q['candidates'][candidate]['mechanism_categories']=categories.split(';')
            q['candidates'][candidate]['mechanism_explanation']=explanation
    evidence['classification_complete']=True
    save(RUN/'mechanism_evidence.json',evidence)
    recommendation={'comparison_conclusion':'Inconclusive accuracy winner: PaperQA2 and KohakuRAG tie on all three aggregate confirmation metrics; the predeclared PaperQA confirmation rule fails.',
        'working_provisional_backbone':'kohaku_source_native',
        'recommendation':'No confirmed accuracy winner. Use KohakuRAG as the working provisional backbone for controlled improvement because it ties PaperQA2 on confirmation accuracy/score with lower measured cost and latency; preserve PaperQA2 and repaired WattBot as controls.',
        'reason':'Confirmation: both native candidates score 0.594074 and 10/18 correct. Median latency 5.45s versus 166.70s; cost $0.027129334 versus $0.080511758. More complete gold-document supply is an overlap proxy, not proof of fact-level retrieval superiority.',
        'mechanism_evidence_sha256':file_hash(RUN/'mechanism_evidence.json'),
        'confirmation_score_sha256':file_hash(RUN/'paired_evaluation.json'),
        'historical_results_separate':True,'classification_complete':True,
        'validation_claim':False,'target_90_percent_achieved':False}
    save(OUT/'step6_recommendation.json',recommendation)
    scores=json.loads((RUN/'paired_evaluation.json').read_text())
    names=dict(zip(order,['Repaired WattBot','PaperQA2','KohakuRAG']))
    lines=['# Step 6: backbone comparison and working selection','',recommendation['recommendation'],'',
        '## Confirmation evidence','',
        'All 54 real predictions froze before the 18 selected development labels entered the unchanged official scorer. The source-preservation audit passed all 54; all 122 native document checkpoint hashes and all 24 historical predictions remain unchanged. The balanced 18-case sample is development evidence, not an unbiased hidden-test estimate. The original eight cases remain separate.','']
    for candidate in order:
        s=scores['candidates'][candidate];op=evidence['operational_summary'][candidate]
        lines += [f"- **{names[candidate]}:** official {s['official_score']:.6f}; correct {round(s['answer_correctness']*18)}/18; citation F1 {s['citation_f1']:.6f}; false abstentions {s['false_abstentions']}; wrong answered values {s['false_answers']}; provider cost ${scores['costs'][candidate]['actual_dollars']}; median completed-question latency {op['elapsed_seconds_median']:.2f}s."]
    lines += ['',f"PaperQA minus WattBot: mean +0.310741, 95% paired bootstrap CI [0.110741, 0.525556]. PaperQA minus Kohaku: mean 0, CI [-0.130556, 0.149074]. The predeclared PaperQA confirmation gate fails. No three-way accuracy winner is established.",'',
        f"Global accounted liability after confirmation: **${scores['global_budget']['charged_dollars']}**; $1.450818400 remains below the $1.80 working ceiling, plus the preserved $0.20 reserve. Confirmation provider charges total $0.121045528, including the incomplete request-bound attempt; one denied socket attempt dispatched no inference and was settled at zero. Legacy conservative liabilities remain included. The empirical $0.080045190 estimate was low; the three-times estimate was not exceeded. Request volume, rather than dollars, required an administrative call-bound amendment.",'',
        'PaperQA had two recorded 500-second wall-clock truncations (q083 and q482). These differ from the original q516 12-step truncation at 226.473 seconds under a 300-second timeout. q342 required an operational restart after the aggregate request limit; both failed native sessions, error checkpoints and all charges are preserved. Completed-question latency excludes failed attempts and worker initialization/interruptions. Native embedding loading and CPU execution are part of this configured comparison. LiteLLM cost-map warnings do not replace authenticated provider cost receipts. An upstream unawaited summary-coroutine warning is preserved in logs.','',
        '## Mechanisms and interpretation','',
        'Kohaku retains genuine pypdf ingestion, Jina sentence/paragraph/section/document indexing and propagation, native query planning, frequency aggregation, duplicate policy and matched-node/parent reconstruction. It supplied all gold documents on 16/18 cases. This is native supplied-context overlap, not recall over every vector hit and not complete operand coverage. q342 demonstrates that the right document can be present without its needed sentence.','',
        'PaperQA retains source-bound original Text objects, Tantivy document search, native BGE dense/MMR passage gathering, model-scored evidence summaries, iterative tools, synthesis and context-ID citation reconstruction. Its recorded search-state union contains all gold documents on 13/18 cases, versus 11/18 in final gathered contexts. Iteration finds the missing 88-model sentence on q342, but repeated gathering also loops without changing documents or recovering missing operands. q279 has a correct scored Boolean without the required comparative evidence; score alone does not establish reasoning fidelity.','',
        'WattBot retrieval ranks include every gold document on 18/18 and final packets include them on 17/18, yet correctness is 4/18. The central failures are source-unit binding, table coordinates, verbatim quote conformance and output wording. Blanket transplantation of its strict proof acceptance policy would risk reproducing twelve false abstentions. Preserve its exact-source identities, Decimal computation, source coordinates and provenance; test their integration separately from an all-or-abstain policy.','',
        'Native parsers, embeddings, prompts, temperatures and output caps differ. The measurements compare configured backbones, not an isolated architecture ablation. Gold-set citation disagreement is distinguished from fabricated or scientifically irrelevant citation. Document coverage does not measure supporting-fact coverage.','',
        'All three figure-stratum cases have answer-bearing text, captions or assertions; their scores do not certify pixel reading. Current equation-structure and genuine chart-value limitations remain separate. No new PDF audit or fabricated source evidence was used.','',
        '## Controlled improvement priorities','',
        'Use Kohaku as the working provisional implementation on operational evidence, preserving PaperQA and the repaired baseline as controls. First test source-bound minimal-answer serialization and deterministic calculations from explicitly scoped operands. Source coordinates should reconstruct exact quotations rather than ask the model to reproduce HTML footnotes. Next test bounded recovery of missing source facets using complete existing retrieval/context mechanisms; q482 and q342 provide concrete within-document/document retrieval failures. Any accepted integration must improve official-scored development outcomes without silently changing native controls; fresh permitted cases must remain label-blind until prediction freeze.','',
        'The inspected MIT-licensed TAT-QA utilities explicitly handle magnitude/percent conventions but use floats and rounding; their normalizer is not a suitable source verifier. Program-of-Thoughts separates semantic operand/program generation from execution, but its unrestricted exec and answer coercion are not adopted. Use the existing bounded Decimal expression evaluator with verified source leaves. Exact pinned source and license copies are in [TAT-QA reference](tatqa_source_reference.json) and [Program-of-Thoughts reference](pot_source_reference.json). Benson exact-type/citation utilities remain useful references; fallback citations and lossy floating-point voting are rejected.','',
        'No TableRAG, M3DocRAG or graph subsystem is justified solely by these category labels. q518 is a wrong cost-parity baseline despite both source operands being supplied; its failure chain requires operand selection and computation, not merely a new parser. The 90% target remains unachieved and must not be inferred from offline checks.','',
        '## Per-question mechanism comparison','',
        'The [structured evidence](confirmation/mechanism_evidence.json) contains complete retrieved/supplied document IDs, original source IDs/text, native summaries, tool actions, official per-question outcomes and cost/latency. The [historical eight-case analysis](step6_mechanism_analysis.md) remains unchanged.','']
    for q in evidence['questions']:
        qid=q['question']['id'];lines += [f"### {qid}: {q['question']['question']}",'',f"Gold: `{q['gold']['answer_value']}`; primary stratum: {q['primary_stratum']}.",'']
        for candidate in order:
            e=q['candidates'][candidate]
            lines += [f"**{names[candidate]}** — `{e['submission']['answer_value']}`; value correct {e['official']['value_correct']}; citation F1 {e['official']['citation_f1']:.4f}. {e['mechanism_explanation']} [Original prediction]({e['prediction']}).",'']
    lines += ['## Reproducibility','',
        '[Frozen protocol](confirmation/protocol.json), [official results](confirmation/paired_evaluation.json), [per-question CSV](confirmation/per_question_results.csv), [prediction freeze](confirmation/prediction_freeze.json), [fidelity audit](confirmation/source_fidelity.json), [request-bound recovery](confirmation/request_bound_recovery.json), [native failed sessions](confirmation/q342_preserved_native_failure_sessions.json). No scorer, protected data, historical prediction or native source checkpoint was modified; no commit or push.']
    (OUT/'STEP6_BACKBONE_RECOMMENDATION.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    print(recommendation['recommendation'])

if __name__=='__main__':build()
