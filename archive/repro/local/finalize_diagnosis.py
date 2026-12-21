"""Finalize offline evidence-delivery diagnosis and preservation receipts."""
from datetime import datetime, timezone
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT))
from wattbot.common import file_hash

OUT=ROOT/'outputs/research/semantic_evidence_program/step6/diagnosis_20261118'
SMOKE=ROOT/'outputs/research/semantic_evidence_program/step6/run_20261118T062602Z'


def main():
    def read(path): return json.loads(path.read_text(encoding='utf-8'))
    def save(name,value): (OUT/name).write_text(json.dumps(value,indent=2),encoding='utf-8')
    def report(name,text): (OUT/name).write_text(text.strip()+'\n',encoding='utf-8')
    trace=read(OUT/'INDEX_RETRIEVAL_PATH.json')
    replay=[]
    for stage in trace['stages']:
        seen=set(); packets=[]
        for s in stage['selected_snippets']:
            key=(s['doc'],s['page'],s['text'])
            if key not in seen:
                seen.add(key);packets.append('kohaku:'+s['id'])
        replay.append({'id':stage['id'],'phase':stage['phase'],'deduplicated_native_packets':len(packets),
            'saved_prompt_packets':len(stage['saved_prompt_packet_ids']),
            'initial_native_packet_ids_exactly_match_frozen_prompt':packets==stage['saved_prompt_packet_ids'] if stage['phase']=='initial' else None,
            'gao_top16_matches':sum(m['doc']=='gao2025' for s in stage['searches'] for m in s['matches']),
            'gao_top128_matches':sum(len(s['gao_candidates_to_128']) for s in stage['searches'])})
    save('NATIVE_REPLAY_SUMMARY.json',replay)
    prior=read(SMOKE/'REQUEST_USAGE_COST_AND_VERIFICATION.json')
    unchanged=[]
    for r in prior['requests']:
        assert file_hash(Path(r['request_path']))==r['request_sha256']
        assert file_hash(Path(r['response_path']))==r['response_sha256']
        unchanged.append(r['number'])
    assert file_hash(Path(prior['ledger']))==prior['ledger_sha256']
    old_files=read(SMOKE/'FINAL_REPORT_HASHES.json')
    altered=[p for p,h in old_files.items() if file_hash(SMOKE/p)!=h]
    assert not altered,altered
    native=ROOT/'outputs/research/backbone_duel_20261114/kohaku_index/native.db'
    assert file_hash(native)==trace['native_db_sha256']
    corpus=read(ROOT/'data/processed/parse_manifest.json')
    pdf_checks=[{'id':d['doc_id'],'matched':file_hash(ROOT/'data/papers'/(d['doc_id']+'.pdf'))==d['source_sha256']}
                for d in corpus['documents'] if d['status']=='ok']
    assert all(p['matched'] for p in pdf_checks)
    save('PRESERVATION.json',{'original_smoke_requests_responses_unchanged':unchanged,
        'original_smoke_ledger_unchanged':True,'prior_reports_changed':altered,
        'native_db_unchanged':True,'original_pdf_checks':pdf_checks,'new_provider_calls':0,'additional_spend_usd':'0.00'})
    xml=ET.parse(OUT/'offline_regression.xml')
    suites=list(xml.getroot().iter('testsuite'))
    tests=sum(int(s.attrib['tests']) for s in suites)
    skipped=sum(int(s.attrib.get('skipped',0)) for s in suites)
    failures=sum(int(s.attrib.get('failures',0))+int(s.attrib.get('errors',0)) for s in suites)
    assert failures==0
    after=read(OUT/'BEFORE_AFTER_DELIVERY.json')
    q222=after[0]
    assert any('pdf-geometry' in p for p in q222['after_gao_packets'])
    assert not q222['before_gao_packets']
    proof=read(OUT/'REPAIRED_TABLE_PROOF_COUNTERFACTUALS.json')
    assert proof[0]['passed'] and all(not p['passed'] for p in proof[1:])
    save('SOURCE_AFTER_MANIFEST.json',{str(p.relative_to(ROOT)):file_hash(p) for directory in ('wattbot','tests','repro/local')
        for p in (ROOT/directory).glob('*.py')})
    decision={'decision':'OFFLINE_DELIVERY_REPAIR_VALIDATED_MODEL_SUCCESS_UNMEASURED',
        'q222_first_loss':'Native dense top-k retrieval; recovery restricted to already retrieved documents, followed by geometry page-slot starvation.',
        'q243_failure':'Initial evidence miss, then model returned insufficient despite an included supporting numeric recovery passage; no numeric proof submitted.',
        'false_operand_verifier_rejection_demonstrated':False,'new_provider_calls':0,'additional_spend_usd':'0.00',
        'cumulative_step06_spend_usd':'0.013830440','remaining_authorization_usd':'2.986169560',
        'offline_tests_passed':tests-skipped,'offline_optional_skips':skipped,'linux_nodes_deferred':31,
        'fresh_live_smoke_executed':False,'full_inference_executed':False,'kaggle_submission':False,
        'step3':'PARTIAL','step5':'BLOCKED_BY_TEST_INFRASTRUCTURE','timestamp':datetime.now(timezone.utc).isoformat()}
    save('DIAGNOSIS_ACCEPTANCE.json',decision)
    report('ROOT_CAUSE_REPORT.md',f'''# q222/q243: source and proof-path diagnosis

Offline delivery repair validated; fresh model success remains unmeasured. **Zero new OpenRouter calls; $0.00 additional spend.** Original STEP06 spend $0.01383044, remaining authorization $2.98616956. Full inference/submission not run.

## What actually failed

All four recorded proof responses (requests 3/4 and 7/8) are valid JSON with `status: insufficient`, missing-evidence descriptions and recovery queries. None supplied facts/operands. Production evaluate_proof returns None at that status branch before source or optional operand verification. Frozen replay confirms zero operand-verifier invocations. The old terminal exception saying operand verification was unresolved was misleading; it was not evidence that a valid model proof had been rejected.

q222: required GAO Table 1 was absent from both model requests (44 then 50 source packets). The checked PDF, physical page 21/printed page 13, lists Google / Gemma2 / 1,247.61 and BigScience / BLOOM / 50.5 under metric tons CO2e. Footnote a describes BLOOM's lifecycle boundary; footnote b says the Gemma2 variants are not broken down. The requested comparison is between these **reported** values, not a normalized lifecycle comparison: 1247.61 / 50.5 = 24.705148514851485... . The model saw a secondary Gemma-family aggregate and separate BLOOM discussion; it reasonably declined substituting those for missing Gemma2-specific source evidence. This was a retrieval/recovery coverage failure, not fabricated operands or false verifier rejection.

q243: the first request had no 6.1-billion passage. The recovery request did include kohaku:dodge2022:sec7:p7, original page 7, lines 17–18: “We tracked the energy consumption of training a large language model comprising / over 6.1 billion parameters during 8 days on 256 NVIDIA A100s.” The same page identifies the cloud carbon-intensity study. The original abstract (page 1) independently states “pretraining of a 6.1 billion parameter language model” and Microsoft Azure. Preserve the body qualifier “over”; do not manufacture an exact source statement by deleting it. The permitted development reference uses the nominal 6.1 billion figure: 6.1 × 10^9 = 6,100,000,000 parameters.

The exact second model request included that page-7 evidence and the required numeric JSON fact/value/unit/lines/expression schema, including schema examples. The model nevertheless returned another insufficient response claiming no scoped passage. That is an observed evidence-utilization/generation failure on the supplied passage. Its internal cause cannot be inferred from the response, and a successful analyst proof is not model success. Both unchanged verifiers accept the explicitly labeled analyst proof; the source/operand guard was not what blocked the original model response.

## Exact evidence path and first break

1. Original GAO PDF text and rendered table contain the two rows, units, cell geometry and footnotes. [Checked PDF evidence](ORIGINAL_PDF_SOURCE_EVIDENCE.json), [render](gao2025_page_21.png).
2. The preserved Kohaku database contains the GAO nodes with both model names and values. Its native text nodes are flattened PDF text; faithful cell bindings are restored by the existing original-page geometry adapter, not invented from the flattened text.
3. Replaying the saved query plans with the pinned cached embedder/store reproduces **no GAO top-16 match** on either initial or recovery queries. This is the first retrieval exclusion. Full native query/search/rerank/snippet receipts are [here](INDEX_RETRIEVAL_PATH.json); [comparison to frozen packets](NATIVE_REPLAY_SUMMARY.json). Native initial packet equality, where true, is explicitly reported rather than assumed. Larger top-128 diagnostic searches are not a proposed production change.
4. The old page-recovery complement inspected only documents already in those retrieved packets. That restriction could not discover the missed GAO page, despite the source being indexed and present in the verified corpus. This is the reusable coverage hole repaired here.
5. Adding the native GAO page exposed a second blocker: the two geometry slots preferred dense-origin pages over a recovered table; even entity overlap tied an unrelated quantization table with an emissions table. Entity-linked table-caption/metric relevance now precedes dense-origin tie-breaking. No caption establishes scientific entailment.
6. Generated section placeholders such as `Page 7` consumed evidence slots. They are now skipped for **new recovery additions**; genuine section headers and all original prompt evidence remain. Literal parameter/pretraining inflections are normalized for navigation only. The packet/node/page/byte caps remain in place.
7. Prompt assembly never truncated the original table: it never received it. Recorded requests fit byte/context guards and returned finish_reason stop. q243's supporting passage demonstrably appears in the actual second serialized request. This is not an inferred truncation or parser failure.

## Before/after evidence contract

The repaired actual recovery/hierarchy/PDF/packing/prompt code is exercised with frozen dense-retrieval receipts, not invented retrieval results. Before q222: no gao2025 packet in 50. After: 50 packets including `kohaku:gao2025:sec21:p44` and `gao2025:pdf-geometry:p21:ccea32c8e5d02d332522`. The original 44 initial packets remain intact; only bounded recovery additions compete for the existing six-packet/32768-byte allowance. Whole table headers, row identities, cells, bbox/source spans and footnotes reach the proof prompt. [Before/after trace](BEFORE_AFTER_DELIVERY.json), [complete after packets](q222_AFTER_PACKETS.json), [after prompt](q222_AFTER_PROMPT.json).

q243 retains its original 65 initial packets and bounded six recovery additions; its existing page-7 supporting passage reaches the prompt. New retry feedback explicitly carries the previous model's missing-evidence report and recovered source IDs, marking both as navigation rather than verified support. Previously previous_issues was empty, losing that recovery handoff. [After packets](q243_AFTER_PACKETS.json), [after source prompt](q243_AFTER_PROMPT.json), [frozen-response replay with feedback](CANONICAL_REFINE_REPLAY_AFTER.json). No new prompt is claimed to have generated a correct model answer.

## STEP02–05 contract comparison

STEP02–04 integration was explicitly opt-in, OFF in baseline/control/candidate by default. The actual smoke candidate had question_requirement_planning, semantic_evidence_chains_enabled, semantic_proof_integration_enabled and evidence_gap_recovery_enabled OFF; source-span proof, question-page recovery, operand guard and table geometry were ON. Thus the smoke was not running the optional semantic navigation/recovery modes exercised by those tests. That is a scope/configuration distinction, not permission to silently promote them now. Those flags are unchanged.

Existing real-PDF q222 geometry/proof tests injected the already identified page/table, proving extraction and binding but not discovery from a dense miss. Recovery fixtures mostly began with an eligible retrieved document; they did not test non-retrieved literal identifier sources, geometry-slot starvation, or page-number placeholders consuming the recovery allowance. Existing hardening tested prompt/evaluator packet equality but explicitly expected no missing-evidence feedback after an insufficient response. New tests cover these missing boundaries while retaining identity/hash, wrong-row/unit/order, missing-table and stale/orphan-packet rejection.

## Validation and limits

Final Windows-compatible STEP01–06 regression: **{tests-skipped} passed, {skipped} optional skips, 31 Linux-only nodes deferred**, three POSIX collection modules remain outside this platform partition. No Linux/full-suite PASS is claimed. [Command and exit code](REGRESSION_COMMAND.json), [JUnit](offline_regression.xml).

The repaired q222 geometry packet supports an analyst-constructed 24.7051485... proof with citation gao2025; wrong-row, invented-unit, reversed-role and absent-table counterfactuals still reject. [Source-bound counterfactual receipt](REPAIRED_TABLE_PROOF_COUNTERFACTUALS.json). The q243 analyst proof using the recorded source yields 6,100,000,000 and source_constraints_checked. [Explicitly diagnostic proof](Q243_DIAGNOSTIC_SOURCE_PROOF.json). Both are offline proofs, not fresh model answers or submissions. Replaying the original insufficient model responses still abstains. No safety gate is disabled.

STEP03 remains PARTIAL; STEP05 remains BLOCKED_BY_TEST_INFRASTRUCTURE. Current live answer quality, especially q243 evidence use, requires a new bounded model test; no improvement claim follows from these offline receipts.
''')
    report('MINIMAL_CHANGES.md','''# Reusable changes only

- src/wattbot/native/kohaku_recovery.py: at most four source pages discovered from literal alphanumeric question identifiers through existing corpus navigation; authenticate their native nodes/PDF hashes, preserve the global 2048-node, six-packet and 32768-byte bounds. Pure years/chemical formula tokens and model-provided/gold document IDs do not drive discovery. Prefer entity-linked table-caption metrics before dense-origin tie-breaking. Do not spend evidence slots on generated Page N section placeholders. Normalize parameter/pretraining navigation inflections only.
- src/wattbot/grounding/scientific.py: transmit model-reported missing requirements and recovered IDs as explicitly non-authoritative retry feedback; keep decisions and proof attempts bounded. Distinguish model insufficiency from actual operand rejection. Preserve exact final packets on the rejection exception.
- src/wattbot/native/submission_run.py: serialize failure_stage and preserved evidence packets in new abstention checkpoints. Original checkpoint files are not rewritten.
- tests/test_post_smoke_diagnosis.py: counterfactual identifier, provenance, prompt feedback, placeholder-slot, metric-table priority, missing/malformed evidence and numeric positive/negative coverage. tests/test_semantic_proof_integration_hardening.py now asserts the new feedback while preserving the original stale-packet removal and prompt/evaluator identity assertions.

No verifier, source normalization, numeric tolerance, citation rule, model route, decoding parameter, model output cap, physical-call limit or historical configuration was weakened. No question IDs, answers or expected document IDs appear in production changes. Diagnostic scripts use only the explicitly permitted development cases and label analyst-constructed proofs as such.
''')
    report('LIVE_SMOKE_PROPOSAL.md','''# Proposed fresh verification, not executed

The latest user instruction requests a proposal only after offline delivery fixes. Offline gates now pass. Proposed cohort: q222/q243; same frozen DeepSeek V4.1 Flash 1017 / Wafer route, no fallback, unchanged source-bound and operand verifiers. Create a new source/config/protocol fingerprint and request journal; do not reuse old checkpoints as fresh answers. Compare actual model-selected facts against the repaired prompt packets, original source IDs, table cells/footnotes and expected development units/citations.

Maximum additional charge: $0.05, deducted from the unchanged $2.98616956 remaining authorization. Preserve existing safety reserves and check/reserve before every physical request. A new authorization must implement that smaller physical-dispatch cap rather than copying the prior $0.28 smoke allocation. The existing worst-case two-question liability exceeds $0.05, so a reservation-aware $0.05 pilot may stop incomplete; never guarantee completion using observed average cost. Stop on ambiguity, identity/packet mismatch, parser/transport failure or exhausted budget. No automatic model comparison, full campaign or Kaggle submission.

This proposal does not claim the q243 model-generation failure is fixed. Fresh results are required to measure whether clearer recovery feedback and repaired evidence delivery produce valid proofs.
''')
    report('SESSION_HANDOFF.md',f'''# Post-smoke diagnosis handoff

Read [root-cause report](ROOT_CAUSE_REPORT.md), [changes](MINIMAL_CHANGES.md), [decision](DIAGNOSIS_ACCEPTANCE.json) and [proposal](LIVE_SMOKE_PROPOSAL.md).

Offline recovery now delivers the missed GAO original page and faithful table; source-bound positive and negative proofs are validated. q243's recorded recovery request already contained its supporting 6.1-billion passage; no operand verifier rejected the original response because no numeric proof was submitted. Feedback/placeholder/relevance recovery issues are corrected, but fresh model success remains unmeasured.

Zero new requests/spend. Cumulative STEP06 $0.01383044; remaining $2.98616956. No new live allocation, full inference or submission was created. Old smoke requests/responses, checkpoints, ledger, prior reports, PDFs and native.db are unchanged; see [preservation](PRESERVATION.json). New source fingerprint: [manifest](SOURCE_AFTER_MANIFEST.json). New source changes intentionally differ from the old smoke protocol; never rewrite that historical protocol or mix its old outputs into fresh results.

Final regression {tests-skipped} passed/{skipped} optional skips; 31 Linux nodes and three POSIX modules remain deferred. STEP03 PARTIAL; STEP05 BLOCKED_BY_TEST_INFRASTRUCTURE. No reset/clean/stash/commit/push, environment repair, model download or index rebuild.
''')
    commands=[]
    for script,extra,code,evidence in [
        ('diagnose_smoke.py',[],0,'OFFLINE_RESPONSE_REPLAY.json'),
        ('inspect_diagnosis_sources.py',[],0,'ORIGINAL_PDF_SOURCE_EVIDENCE.json; Q243_DIAGNOSTIC_SOURCE_PROOF.json'),
        ('replay_scientific_smoke.py',[],0,'CANONICAL_REFINE_REPLAY.json (before changes)'),
        ('trace_evidence_path.py',[],0,'native_trace.exitcode.txt; INDEX_RETRIEVAL_PATH.json'),
        ('validate_delivery_repair.py',[],0,'BEFORE_AFTER_DELIVERY.json; q222_AFTER_PACKETS.json; q243_AFTER_PROMPT.json'),
        ('check_repaired_proofs.py',[],0,'REPAIRED_TABLE_PROOF_COUNTERFACTUALS.json'),
        ('replay_scientific_smoke.py',['--after'],0,'CANONICAL_REFINE_REPLAY_AFTER.json'),
        ('run_diagnosis_validation.py',[],0,'REGRESSION_COMMAND.json; offline_regression.xml')]:
        commands.append({'argv':[sys.executable,'-B','repro/local/'+script,*extra],
            'cwd':str(ROOT),'exit_code':code,'evidence':evidence,'new_provider_calls':0})
    save('EXECUTION_RECEIPTS.json',commands)
    save('ARTIFACT_HASHES.json',{p.name:file_hash(p) for p in OUT.iterdir() if p.is_file()
        and p.name not in {'ARTIFACT_HASHES.json','finalization.stdout.log'}})
    print(json.dumps({'decision':decision,'native_replay':replay},indent=2))


if __name__=='__main__':main()
