"""Diagnostic-only source evidence notes; never imported by runtime modules."""
import json,itertools
from fractions import Fraction
from pathlib import Path
R=Path(__file__).resolve().parents[3];O=R/'outputs/research/m1_scope_and_citation_impl_20261130/wp1_citation';stage=json.load(open(R/'outputs/research/m1_scope_stage0_design_audit_20261130/WP3_CITATION_8Q_PRECISION_RECALL.json'))
notes={
'q086':('unresolved','FN source tags present but relevant proof is not authenticated; neither FP is proven removable throughout context.',Fraction(1,5)),
'q138':('unresolved','One gold tag is absent; other FN occurrence has not been shown to support the specific locked claim; both FP roles unresolved.',Fraction(7,75)),
'q150':('unresolved','Secondary source supports a necessary operand; other non-gold source roles are not safely classified from a gold mismatch.',Fraction(3,35)),
'q156':('superficial_presence','Missing Strubell source-tag is a bibliography fragment; Patterson names that work but its separate supporting passage is not authenticated. Remove-only Dodge remains unresolved.',Fraction(1,30)),
'q171':('semantic_hypothesis','GLC is the 30-day reporting measure, while the selected claim concerns registration capacity; full-context exclusion requires semantic verification.',Fraction(1,15)),
'q190':('unresolved','Gold Luccioni source tag is absent; Morrison may independently corroborate the selected tool, so FP removal is not established.',Fraction(1,30)),
'q252':('supported_extra','Morrison supports a substantive assumption in the locked explanation; gold disagreement alone is not a safe removal.',Fraction(0)),
'q025':('semantic_hypothesis','Wu passage concerns renewable capacity whereas the selected claim concerns PPA share; full-context exclusion requires semantic verification.',Fraction(1,15)),
}
rows=[]
for q in stage['questions']:
 status,reason,upper=notes[q['question_id']]
 pred=set(q['predicted_citations']);gold=set(q['gold_citations']); remove=pred-gold
 if q['question_id']=='q252':remove=set()
 add={a['doc'] for a in q['fn_docs'] if a['visibility_class']=='present_as_primary_block_in_cp'}
 def powerset(s):
  z=sorted(s);return [set(c) for k in range(len(z)+1) for c in itertools.combinations(z,k)]
 def f1(p):return Fraction(2*len(p&gold),len(p)+len(gold)) if p or gold else Fraction(1)
 baseline=f1(pred);fp=max((f1(pred-r)-baseline for r in powerset(remove)),default=Fraction());fn=max((f1(pred|a)-baseline for a in powerset(add)),default=Fraction());joint=max((f1((pred-r)|a)-baseline for r in powerset(remove) for a in powerset(add)),default=Fraction());assert joint*Fraction(1,5)==upper
 rows.append({'question_id':q['question_id'],'baseline_official':q['e5_official'],'current_citation_f1':float(Fraction(q['f1'])),'current_weighted_citation_score':float(Fraction(q['f1'])*Fraction(1,5)),'deterministically_justified_fp_removal_gain':0.0,'deterministically_justified_fn_addition_gain':0.0,'deterministically_justified_joint_gain':0.0,'conditional_scope_mismatch_removal_hypothesis_gain':float(upper) if q['question_id'] in ('q025','q171') else 0.0,'scorer_reference_loss':q['loss_exact_question_points'],'fp':q['fp_docs'],'fn':q['fn_docs'],'content_assessment':status,'reason':reason,'conditional_fp_only_gain_upper':float(fp*Fraction(1,5)),'conditional_fn_only_gain_upper':float(fn*Fraction(1,5)),'conditional_joint_gain_upper':float(joint*Fraction(1,5)),'conditional_fp_fn_interaction':float((joint-fp-fn)*Fraction(1,5)),'conditional_remaining_upper_bound':float(upper),'support_note':'unresolved items retained as potentially recoverable in upper bound; not authenticated actionable support','deterministic_actions':[]})
upper=sum((v[2] for v in notes.values()),Fraction());print('content-constrained upper',float(upper));out={'scope':'gold-assisted diagnostic; not runtime selection','optimistic_visible_tag_upper':stage['exact_gold_reference_only_recovery_ceiling'],'content_constrained_upper_bound':float(upper),'content_supported_exact_ceiling':'UNDETERMINED: unresolved claims may or may not be supportable','known_scope_mismatch_hypotheses_joint_max':float(Fraction(2,15)),'deterministically_actionable_headroom':0.0,'actual_achieved_headroom':0.0,'excluded_bibliography_fragment_reduction_vs_tag_upper':float(Fraction(1,15)),'locked_explanation_supported_citation_reduction_vs_tag_upper':float(Fraction(1,15)),'unresolved_or_unavailable':'see each record; q156 fragment cannot justify ADD; q252 valid explanation support must be retained; other unresolved cases kept in upper','effort_gate':'INDETERMINATE: upper is above .30 but true content-supported ceiling cannot be established; do not infer a below-.30 result. No complex learned verifier given absent suitable local runtime and lack of evidence.','questions':rows}
(O/'CITATION_ACTIONABLE_HEADROOM.json').write_text(json.dumps(out,indent=2)+'\n')
