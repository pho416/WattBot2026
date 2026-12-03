"""Mechanism assessment and label-blind balanced confirmation declaration."""
from collections import Counter
import csv
from datetime import datetime, timezone
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path('E:/WattBot2026')
sys.path.insert(0, str(ROOT))
from wattbot.api_budget import SharedBudget
from wattbot.benchmark import eligible, selected_inputs
from wattbot.common import digest, file_hash, reference_ids
from wattbot.storage import save
OUT = ROOT / 'outputs/research/backbone_duel_20261114'
CANDIDATES = ['repaired_wattbot', 'paperqa_source_native', 'kohaku_source_native']
LABELS = dict(zip(CANDIDATES, ['Repaired WattBot', 'PaperQA2', 'KohakuRAG']))

# Categories are mechanism diagnoses, not alternative scoring rules.
FINDINGS = {
 'q562': [
  ([], 'Exact Xia p4 statement supplies 53%; source quote and unit are verified. No chart estimation is needed.'),
  ([], 'Native gathered/used Xia p4 summaries preserve the printed 53% statement; aliases remain bound to xia2024. The answer adds unnecessary caveats but the required value is supported.'),
  ([], 'The native sentence/parent context includes the printed 53% statement. Retrieval, native generation and source citation succeed.')],
 'q516': [
  (['incomplete_supporting_evidence','wrong_scope_avoided','genuine_abstention'], 'GreenServ is retrieved, but assembled evidence contains the 31% RANDOM-baseline statement rather than the 64% LARGEST-baseline statement. The model genuinely abstains instead of substituting a different comparator. This is a false abstention against the unchanged gold, not a corpus-unanswerable case.'),
  (['incomplete_supporting_evidence','runtime_truncation','genuine_abstention'], 'Repeated gathering retains GreenServ p2 random-routing 31% and unrelated CarbonEdge savings. None of its historical paid request text contains the required largest (64%) passage. Twelve tool-selection turns finish with reset, followed by upstream fallback gen_answer. Original execution_error elapsed=226.473s, below the configured 300s timeout, with max_timesteps=12: the evidence supports STEP-LIMIT truncation, not a wall-clock timeout. The final genuine native fallback cannot answer from its incomplete evidence.'),
  (['retrieval_failure','incomplete_supporting_evidence','wrong_scope_avoided','genuine_abstention'], 'GreenServ is absent from the native supplied-context documents. A 70% result against a workload-unaware baseline is correctly rejected as the wrong comparator. This is a document retrieval miss followed by a genuine, scored false abstention.')],
 'q470': [
  ([], 'Amazon p17 explicitly reports 19,000 vans within 24,000 electric vehicles. No double-counting of earlier-year vans occurs.'),
  ([], 'The relevant Amazon passage is gathered and used. Native summaries distinguish 19,000 global vans from 11,800 US Rivian vans and 300+ European Rivian vans.'),
  ([], 'The native Amazon context preserves 19K+ vans; generation returns 19000 with the original document ID.')],
 'q514': [
  ([], 'The exact Griggs p1 sentence states that Llama2-70b BF16 requires two A100-80GB GPUs; the proof anchors that quote.'),
  (['incomplete_supporting_evidence','reasoning_beyond_supplied_evidence','citation_attribution_failure'], 'The final gathered contexts omit the exact Griggs p1 sentence. Used material is the Griggs p9 GPU-specification table and an unrelated Caravaca model table. A gather question introduces 140GB BF16 weights, and summaries/answer infer ceil(140/80)=2. The official value is correct, but the stated model-specific requirement is not directly supported by the used passages; the answer calls it a lower bound. Extra Caravaca citation reduces official F1 to 2/3.'),
  ([], 'Native Griggs p1 sentence and parent contain the exact two-GPU requirement. The direct answer and citation succeed without the memory-capacity inference.')],
 'q338': [
  ([], 'Chung p1 exact self-introduction names ML.ENERGY Benchmark, which the verified answer quotes.'),
  (['citation_attribution_failure'], 'Adaptive gathering identifies ML.ENERGY correctly, but synthesis also discusses Watt Counts. The exported union of all used-context document IDs includes Argerich in addition to the gold Chung document, reducing F1 to 2/3. Argerich does discuss related benchmarks, so this is gold-set over-attribution rather than a fabricated source.'),
  (['evidence_selection_or_ambiguity','genuine_abstention'], 'Chung p1 and its exact We present the ML.ENERGY Benchmark sentence are in the supplied native parent context. Retrieval did not miss the answer. Generation refuses to select one among several plausible benchmark suites for the underspecified recent-paper stem. The unit placeholder is understood here; this is conservative ambiguity handling, not the proven q301 sentinel failure.')],
 'q301': [
  (['citation_attribution_failure'], 'Morrison embodied manufacturing impacts support False. An additional Anthony CPU/DRAM-vs-GPU energy citation is outside the one-document gold set; F1=2/3. The lifetime claim is supported by Morrison, while the operational-component argument alone would not establish lifecycle scope.'),
  (['citation_attribution_failure'], 'The native answer correctly distinguishes operational from embodied impacts using Morrison and Wu. Wu is scientifically relevant additional lifecycle evidence, but outside the one-document gold set, so official F1=2/3. This is citation-set precision, not an invented reference.'),
  (['answer_format_adapter_error','wrong_unit_sentinel_semantics'], 'Native prose explicitly answers False and cites manufacturing/lifecycle passages. Its explanation then says answer_unit is is_blank, so answer_value must be is_blank. The task adapter trusts that value, clears references and exports an abstention. This is a unit-sentinel/task-contract failure despite a semantically correct native answer; it must not be attributed to weak retrieval or reasoning.')],
 'q085': [
  (['answer_format_adapter_error','proof_table_coordinate_failure'], 'Both energy operands are supplied. The actual generated proof proposes 1287/24.1 using a quoted energy row, but its cell row=13 points elsewhere in the parsed grid; the unchanged verifier rejects it with Table fact must quote its complete original row. This is failed proof-coordinate/quote conformance, not missing retrieval or a demonstrated division error.'),
  (['wrong_numeric_precision','evidence_selection_or_ambiguity'], 'The original paper genuinely says ~55X less energy; PaperQA uses that rounded comparison. It also gathers a 24 MWh GShard passage but does not use it to calculate the ratio. Gold accepts the range [52.5,54.7], so 55 is outside the original tolerance. This is numeric granularity/evidence choice rather than a fabricated 55 or a shown arithmetic mistake.'),
  ([], 'Native paragraph reconstruction supplies GPT-3 1287 MWh and GShard 24 MWh. Generation calculates 1287/24=53.625, within the original gold range. Both operands, scope and units survive the native context.')],
 'q215': [
  (['answer_format_adapter_error','proof_quote_fidelity_failure'], 'The IEA p244 packet contains both 1.65 and 0.5 L/kWh. Two actual proof attempts propose those values and a pair, but change the HTML superscript/footnote in the original WUE<sup>5</sup> quote. The unchanged exact-quote verifier rejects the purported verbatim quote. No operand/unit or retrieval miss is established.'),
  ([], 'Native used IEA p244 context supplies both values; the existing paid task formatter emits (1.65,0.5), retaining the bound original citation.'),
  (['answer_format_adapter_error'], 'Native retrieval, prose, numbers, units and iea2025 citation are correct. answer_value is the bare string 1.65, 0.5. The unchanged official parser does not treat bare comma-separated text as its required list syntax. This is purely final serialization; the historical submission and score remain untouched.')],
}


def assessment():
    inventory = json.loads((OUT / 'step6_evidence_inventory.json').read_text())
    ledger_path = ROOT / 'outputs/research/backbone_api_budget'
    ledger = json.loads((ledger_path / 'global_budget.json').read_text())
    for e in ledger['entries']:
        assert e['status'] == 'completed'
        response = json.loads((ledger_path / f'response-{e["number"]:04d}.json').read_text())
        assert Decimal(str(response['usage']['cost'])) == Decimal(e['actual_cost'])
    budget = SharedBudget.for_workspace(ROOT).receipt()
    for item in inventory['questions']:
        for i, candidate in enumerate(CANDIDATES):
            entry = item['candidates'][candidate]
            categories, explanation = FINDINGS[item['question']['id']][i]
            entry['mechanism_categories'] = categories or ['success']
            entry['mechanism_explanation'] = explanation
            entry['exported_citation_documents'] = reference_ids(entry['submission']['ref_id'])
    result = {'created_at':datetime.now(timezone.utc).isoformat(), 'questions':inventory['questions'],
        'classification_complete':True, 'budget_verified':budget, 'paid_calls':0,
        'historical_artifacts':{'paired_evaluation_sha256':file_hash(OUT/'paired_evaluation.json'),
            'prediction_freeze_sha256':file_hash(OUT/'prediction_freeze.json'),
            'scorer_sha256':file_hash(ROOT/'Score.py')},
        'observability_limit':'PaperQA historical search tools returned paper counts, not a complete ID list. Gathered-context IDs and all saved paid actions/requests are available. Kohaku doc citations do not identify which individual snippets the model attended to.',
        'confirmed_winner':False,
        'recommendation':'Retain PaperQA2 provisionally; the eight-case result is confounded by task-contract/serialization and mixed stopping bounds and does not establish stronger native retrieval.'}
    save(OUT / 'step6_mechanism_analysis.json', result)
    lines = ['# Mechanism-level backbone assessment', '',
        result['recommendation'], '',
        'All 24 saved predictions, native traces, source contexts, original paid requests/responses and the first official evaluation were read. Historical predictions, scores, native source checkpoints and protected data are unchanged. The original eight are exposed development/debugging cases.', '',
        '## What the first scores establish', '',
        '- PaperQA2: official 0.762500, correct 6/8, mean citation F1 0.750000.',
        '- Repaired WattBot: official 0.635417, correct 5/8, citation F1 0.583333.',
        '- KohakuRAG: official 0.550000, correct 4/8, citation F1 0.625000.',
        '- No altered-rule rescoring or counterfactual corrected score is used. Citation-set penalties are distinguished from fabricated or scientifically irrelevant citations.', '',
        '## Important corrections to the earlier runtime narrative', '',
        'Kohaku q301 is a proven unit-sentinel adapter failure: native prose says False, but its value field becomes is_blank. Kohaku q215 is a proven list-serialization failure. Neither establishes weak native reasoning.', '',
        'PaperQA q516 is recorded as native status truncated. Twelve paid tool-selection turns end in reset, then upstream fallback gen_answer; the original failed-adapter receipt reports 226.473 seconds with a 300-second timeout and a 12-timestep cap. This supports a step-cap truncation, not a wall-clock timeout. The misleading historical native_timeout_fallback flag is a test of generic status==truncated. The original receipt/output is preserved.', '',
        'On q514, PaperQA earns the correct value without gathering the exact Griggs requirement sentence: it infers a lower bound from 80GB GPU capacity and a 140GB model-weight assumption introduced in a gather question. Kohaku and WattBot retrieve the direct statement. A high score is not evidence that PaperQA passage retrieval is stronger.', '',
        result['observability_limit'], '', '## Per-question comparison', '']
    for item in result['questions']:
        lines += [f"### {item['question']['id']}: {item['question']['question']}", '']
        for candidate in CANDIDATES:
            e = item['candidates'][candidate]
            lines += [f"**{LABELS[candidate]}** — answer `{e['submission']['answer_value']}`; official row {e['official']['official_row_score']:.6f}; citation F1 {e['official']['citation_f1']:.6f}.", '',
                'Retrieved/supplied documents'+(' (gathered-context subset; complete search-hit IDs not saved)' if candidate=='paperqa_source_native' else '')+': '+', '.join(e['retrieved_documents'])+'.', '',
                'Exported answer citations: '+(', '.join(e['exported_citation_documents']) or 'none')+'.', '',
                'Mechanism: **'+', '.join(e['mechanism_categories'])+'**. '+e['mechanism_explanation'], '',
                f"[Historical prediction]({(ROOT/e['prediction_path']).relative_to(OUT).as_posix()}) contains the full original context, quotes and native answer; the [structured assessment](step6_mechanism_analysis.json) preserves the source IDs/pages, evidence text/summaries, proof fields and paid trajectory actions.", '']
    lines += ['## Actual architectural strengths and limits', '',
        '- **Native retrieval:** PaperQA searches documents lexically with Tantivy, then embeds/ranks chunks with local BGE and MMR inside fetched documents. Its agent can repeat or refine searches. Kohaku uses global Jina vector search over native sentence/paragraph/section/document nodes, query expansion and frequency reranking. It is not a top-down hierarchical routing search. Different parsers, chunk boundaries, embedding models and settings confound an architecture-only comparison.',
        '- **Context reconstruction:** Kohaku explicitly expands native parents; this exposes complete nearby prose/tables and both operands on q085, but adds duplicate/long contexts and required a larger finite request ceiling. PaperQA compresses and scores evidence before synthesis; useful focus also risks omitting operands or preferring approximate summaries. On q085, raw 24 MWh evidence survives but is not used in the final reasoning.',
        '- **Evidence gathering:** PaperQA can change questions/searches and revisit evidence. This supplies the successful IEA pair and categorical answers, but q516 repeats incomplete gathering without recovering the largest-baseline passage. Kohaku performs a bounded planner/retrieve/generate pass, and on q516 misses GreenServ entirely. Document presence alone does not measure supporting-passage recall.',
        '- **Citations:** PaperQA binds native context IDs through immutable provenance; extra contextual discussion expands exported document citations and can lower official precision. Kohaku returns model-selected document IDs checked against its actual context; this validates identity, not entailment. WattBot verifies original quotes/operand bindings but rejects malformed proof coordinates/quotes even when the needed facts are available.',
        '- **Reasoning:** All use the same paid answer-model family here, but evidence compression, question prompting and task serialization differ. PaperQA does not show superior arithmetic on q085; Kohaku calculates the right ratio. The baseline offers executable numeric/unit checking, with costly false refusals caused by proof-format fidelity errors.',
        '- **Stopping:** PaperQA owns an iterative native tool loop, native Complete and fallback generation after truncation. Kohaku has a short fixed planner/answer path. WattBot has one bounded evidence recovery and a retained verifier. The initial PaperQA mixed 12-step/300s and uncapped/500s settings are a comparison confound; confirmation must use one predeclared setting.',
        '- **Operating cost:** Current-ledger charges include 303 PaperQA calls/$0.019069390, 16 Kohaku calls/$0.010427156 and 12 WattBot calls/$0.006079094. All are cheap with this model, but PaperQA uses far more model calls. Cohort HTTP wait totals and adapter-reprocessing times do not establish an end-to-end speed ranking.', '',
        '## Highest-value controlled tests later', '',
        '1. Keep source leaf/parent context as a controlled evidence-preservation factor, especially for tables and paired numeric operands, without assuming Kohaku retrieval wins globally.',
        '2. Test the WattBot quote/operand/unit verifier with independently corrected proof-coordinate serialization; retain checks and measure both false answers and false abstentions.',
        '3. Test evidence-progress-aware stopping and primary-answer-only citation attribution for PaperQA separately. No architecture merger, TableRAG, M3DocRAG or HippoRAG is implemented.', '',
        '## Decision and confirmation gate', '',
        'Retain PaperQA2 provisionally. The next protocol must exclude these eight and all documented historical exposure, balance permitted evidence types, retain all 64 locked development and 49 frozen validation IDs, repair the native task-contract asymmetry without changing scientific reasoning, capture complete search-state provenance, and use uniform stopping bounds. A confirmation comparison must be judged as a complete paired sample, with no error-to-NA conversion or case replacement.', '',
        f"Verified global accounted liability is ${budget['charged_dollars']}; remaining working allowance is ${budget['remaining_working_dollars']} beneath the $1.80 ceiling, with $0.20 reserved under the $2.00 hard cap. Every one of the 331 current-ledger entries matches its saved provider usage.cost receipt. This assessment itself uses no paid calls.", '']
    (OUT / 'step6_mechanism_analysis.md').write_text('\n'.join(lines), encoding='utf-8')
    print('classified_cases',len(FINDINGS)*3,'ledger_receipts_verified',len(ledger['entries']))


def predeclare():
    allowed, development, blocked = eligible(ROOT)
    split = json.loads((ROOT/'data/splits/retrieval_seed2026.json').read_text())
    lock = json.loads((ROOT/'outputs/research/LOCKED_DEV_EVAL_MANIFEST.json').read_text())
    assert len(lock['question_ids']) == 64 and len(split['validation']) == 49
    exposed = set()
    for directory in (ROOT/'outputs').rglob('questions'):
        exposed.update(p.name.split('.')[0] for p in directory.glob('q*.json') if len(p.name.split('.')[0])==4)
    for name in ['selection.json','protocol.json']:
        for path in (ROOT/'outputs').rglob(name):
            exposed.update(json.loads(path.read_text(encoding='utf-8-sig')).get('question_ids',[]))
    ledger = json.loads((ROOT/'outputs/research/backbone_api_budget/global_budget.json').read_text())
    exposed.update(e['question_id'] for e in ledger['entries'])
    fresh = allowed - exposed
    fields = ['Quote','Table','Math','Figure','CrossPaper','Reconcile']
    flags = {}
    for row in csv.DictReader((ROOT/'data/raw/train_QA.csv').open(encoding='utf-8-sig',newline='')):
        if row['id'] not in fresh:
            continue
        flags[row['id']] = {k:row[k].strip().lower() in {'1','1.0','true','yes'} for k in fields}
        flags[row['id']]['numeric_unit'] = row['answer_unit'].strip().lower() not in {'','is_blank'}
    seed = 'wattbot-step6-balanced-confirmation-2026-11-14'
    strata = ['Figure','CrossPaper','Math','Table','Quote','numeric_unit']
    slots = [(s,i) for s in strata for i in range(3)]
    ordered = sorted(fresh,key=lambda q:hashlib.sha256((seed+':'+q).encode()).hexdigest())
    assigned = {}
    def match(slot,seen):
        for qid in ordered:
            if qid in seen or not flags[qid][slot[0]]:
                continue
            seen.add(qid)
            if qid not in assigned or match(assigned[qid],seen):
                assigned[qid]=slot
                return True
        return False
    assert all(match(slot,set()) for slot in slots), 'Balanced independent sample unavailable'
    ids = sorted(assigned,key=lambda q:hashlib.sha256((seed+':order:'+q).encode()).hexdigest())
    assert len(ids)==18 and set(ids)<=fresh and not set(ids)&set(split['validation'])
    budget=SharedBudget.for_workspace(ROOT).receipt()
    actual=Decimal(budget['new_actual_dollars'])
    estimate=actual*Decimal(18)/Decimal(8)
    directory=OUT/'confirmation'
    assert not directory.exists(), 'Preserve the first confirmation declaration'
    directory.mkdir()
    protocol={'schema':2,'comparison_stage':'step6_confirmation','created_at':datetime.now(timezone.utc).isoformat(),
        'seed':seed,'question_ids':ids,'size':18,'candidates':CANDIDATES,
        'selection':'Deterministic SHA256 order, bipartite unique assignment of three cases to each predeclared evidence-type stratum; metadata flags/unit only, no answers or reference labels.',
        'primary_stratum':{q:assigned[q][0] for q in ids},'evidence_flags':{q:flags[q] for q in ids},
        'available_fresh_type_counts':{k:sum(v[k] for v in flags.values()) for k in fields+['numeric_unit']},
        'documented_exposure_ids':sorted(exposed&allowed),'fresh_pool_count':len(fresh),
        'exposure_limit':'Documented exposure excluded; undocumented historical human/model exposure cannot be certified.',
        'locked_development_count':64,'frozen_validation_count':49,
        'split_sha256':file_hash(ROOT/'data/splits/retrieval_seed2026.json'),
        'lock_sha256':file_hash(ROOT/'outputs/research/LOCKED_DEV_EVAL_MANIFEST.json'),
        'scorer_sha256':file_hash(ROOT/'Score.py'),
        'historical_protocol_sha256':file_hash(OUT/'protocol.json'),
        'mechanism_analysis_sha256':file_hash(OUT/'step6_mechanism_analysis.json'),
        'resources':{'kohaku_index':str(OUT/'kohaku_index'),
            'kohaku_manifest_sha256':file_hash(OUT/'kohaku_index/manifest.json'),
            'paperqa_source_index':'Existing 122-document native prepared index; copy to run-local query cache, do not rebuild source corpus.'},
        'fairness':{'answer_model':'deepseek/deepseek-v4.1-flash-1017',
            'paperqa_timeout_seconds':500,'paperqa_max_timesteps':None,
            'native_task_contract':'is_blank unit means no numeric unit, not abstention; Boolean answer values 1/0; list of required values (a,b), numeric ranges [lo,hi]; no new scientific inference added by task serialization.',
            'kohaku_jina_configuration':'unchanged','algorithms':'Current native candidates; no hybrid; neutral task-contract repair only',
            'candidate_order':'Rotate three candidates by question index; model/source settings frozen before first dispatch.',
            'trajectory_capture':'Native session/action history, complete search-state document/chunk IDs, supplied/used provenance, upstream source traces and physical provider cost receipts.'},
        'budget':{'global_hard_cap':'2.00','global_working_cap':'1.80','reserve':'0.20',
            'accounted_liability_before':budget['charged_dollars'],'remaining_working_before':budget['remaining_working_dollars'],
            'empirical_full_three_candidate_estimate':str(estimate),
            'three_times_empirical_estimate':str(estimate*3),
            'aggregate_call_bound_needed':1536,
            'policy':'Reserve each actual serialized request before dispatch. All retries count. Dollar ceiling dominates call bound. Empirical estimate is not a funded worst-case completion guarantee; unknown charges halt execution.'},
        'decision_rule':{'confirm_paperqa':'All 54 predictions must finish without unresolved task-adapter/fidelity failures; PaperQA must have a positive mean paired official-score difference and a strictly positive 95% paired bootstrap CI lower bound versus BOTH candidates, with answer correctness no lower than either. Otherwise retain provisionally or conclude inconclusive.',
            'bootstrap_seed':20261114,'bootstrap_resamples':20000,
            'reporting':'Report fixed primary strata and multi-label slices, score/correctness/citation F1, errors, false abstentions, wrong answered values, costs; no post-label tuning or case replacement.'},
        'protected_policy':'Do not select or surface protected questions/answers; no locked/frozen modifications.',
        'errors':'Preserve errors; never turn execution failure into NA or silently remove cases. Any incomplete 18x3 comparison is inconclusive.',
        'implementation_policy':'Implement only reproducible evaluation instrumentation and neutral task serialization; source checkpoints and all historical predictions remain immutable.'}
    save(directory/'protocol.json',protocol)
    rows=selected_inputs(ROOT,ids)
    save(directory/'inputs.json',rows)
    save(directory/'input_receipt.json',{'protocol_sha256':file_hash(directory/'protocol.json'),
        'inputs_sha256':file_hash(directory/'inputs.json'),'inputs_digest':digest(rows)})
    print('predeclared_ids',ids,'primary_counts',dict(Counter(protocol['primary_stratum'].values())),
        'empirical_dollars',str(estimate),'three_times',str(estimate*3))


if __name__=='__main__':
    assessment()
    if '--predeclare' in sys.argv:
        predeclare()
