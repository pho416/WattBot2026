"""Final offline continuation receipt and recoverable implementation snapshot."""
from dataclasses import asdict
from datetime import datetime, timezone
from decimal import Decimal
import difflib
import json
from pathlib import Path
import re
import subprocess
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[3]
OUTPUT = Path(__file__).parent
sys.path.insert(0, str(ROOT))

from wattbot.api_budget import SharedBudget
from wattbot.common import file_hash, workspace_path
from wattbot.contracts import ContractError, EvidenceError, Question
from wattbot.corpus import Corpus
from wattbot.scientific import evaluate_proof, fact_value, native_packets, numbers
from probe_table_continuation import replay


def run():
    receipt = OUTPUT / 'step7_final_validation.json'
    snapshot = OUTPUT / 'source_after_step7.zip'
    patch = OUTPUT / 'step7_implementation.patch'
    if any(path.exists() for path in (receipt, snapshot, patch)):
        raise RuntimeError('Refusing to replace completed final validation')
    corpus = Corpus.load(ROOT)
    source = ROOT / 'outputs/research/backbone_duel_20261114/answer_head'
    frozen = json.loads((source / 'prediction_freeze.json').read_text())['predictions']
    previous = {record['id']: record for record in json.loads((OUTPUT / 'scientific_saved_response_replay.json').read_text())['records']}
    parity = []
    for raw in json.loads((source / 'inputs.json').read_text()):
        question = Question.from_dict(raw)
        checkpoint = source / 'questions' / (question.id + '.json')
        if file_hash(checkpoint) != frozen[question.id]:
            raise RuntimeError('Historical paid proof changed')
        original = json.loads(checkpoint.read_text())
        control_path = workspace_path(ROOT, original['native_control_path'])
        if file_hash(control_path) != original['native_control_sha256']:
            raise RuntimeError('Historical native control changed')
        native = json.loads(control_path.read_text())
        submission, errors, verified = replay(evaluate_proof, original, question, native, native_packets(native, corpus))
        unchanged = submission == previous[question.id]['submission']
        if not unchanged:
            raise RuntimeError('Saved-response regression requires source review')
        parity.append({'id':question.id,'unchanged':unchanged,'verified':verified,'errors':errors})
    old_probe = json.loads((OUTPUT / 'step7_native_table_probe.json').read_text())
    table_results = []
    for page in old_probe['pages']:
        new_packets = corpus.recover_tables(page['doc_id'],page['page'])
        old_tables = {tuple(packet['table']['bbox']):packet for packet in page.get('packets',[])}
        for packet in new_packets:
            changed_cells, blocked = [], []
            for row_index,row in enumerate(packet.table['rows']):
                for column,value_text in enumerate(row['cells']):
                    detector_text = row['detector_cells'][column]
                    if detector_text != value_text:
                        changed_cells.append({'row':row_index,'column':column,'detector_text':detector_text,
                                              'original_pdf_text':value_text,'bbox':row['cell_bboxes'][column]})
                    tokens = list(numbers(value_text))
                    if not tokens:
                        continue
                    raw = {'id':'diagnostic','evidence_id':packet.id,'lines':[1,1],
                           'cell':{'row':row_index,'column':column},'value':str(tokens[0][1]),'unit':'1',
                           'unitless_rationale':'Source-binding diagnostic only, not an answer or unit inference.',
                           'scope_rationale':'Original source cell selected for extraction diagnostics, not a benchmark answer.'}
                    try:
                        fact_value(raw,packet)
                    except (ContractError,EvidenceError) as error:
                        blocked.append({'row':row_index,'column':column,'reason':str(error)})
            table_results.append({'doc_id':packet.doc_id,'page':packet.page,
                'old_geometry_present':tuple(packet.table['bbox']) in old_tables,
                'changed_cell_texts':changed_cells,'source_fidelity_blocks':blocked,'packet':asdict(packet)})
    baseline = json.loads((OUTPUT / 'continuation_verification.json').read_text())
    ledger = ROOT / 'outputs/research/backbone_api_budget/global_budget.json'
    if file_hash(ledger) != baseline['ledger_sha256']:
        raise RuntimeError('Canonical accounting changed unexpectedly')
    budget = SharedBudget.for_workspace(ROOT).receipt()
    if file_hash(ledger) != baseline['ledger_sha256']:
        raise RuntimeError('Budget verification changed accounting')
    manifests = json.loads((OUTPUT / 'file_manifest.before.json').read_text())
    metadata_changes = []
    checked = 0
    for record in manifests:
        name = record['path']
        if record.get('protected_content_not_read') or name.startswith(('indexes/','data/papers/')) or name.startswith('outputs/research/backbone_duel_20261114/kohaku_index/'):
            stat = (ROOT / name).stat()
            checked += 1
            if (stat.st_size,stat.st_mtime_ns)!=(record['bytes'],record['mtime_ns']):
                if record.get('protected_content_not_read') or file_hash(ROOT/name)!=record['sha256']:
                    raise RuntimeError('Protected metadata or authenticated index bytes changed')
                metadata_changes.append({'path':name,'original_sha256_unchanged':True,'timestamp_only':True})
    scorer_hash = file_hash(ROOT / 'Score.py')
    if scorer_hash != '73f3099ae1e680f71abddc5be8a6fd462c693ad021289acf3022f261c7edd5c4':
        raise RuntimeError('Protected source/index/scorer preservation differs')
    with zipfile.ZipFile(OUTPUT/'source_before_step7.zip') as archive:
        before = {name:archive.read(name) for name in archive.namelist()}
    paths = sorted({*before,*('wattbot/pdf_tables.py','tests/test_pdf_tables.py')})
    changes = []
    delta = []
    with zipfile.ZipFile(snapshot,'x',zipfile.ZIP_DEFLATED) as archive:
        for name in paths:
            payload = (ROOT/name).read_bytes()
            if re.search(rb'sk-or-v1-[A-Za-z0-9]{32,}',payload):
                raise RuntimeError('Refusing a source snapshot containing a credential')
            archive.writestr(name,payload)
            if payload != before.get(name,b''):
                changes.append(name)
                delta.extend(difflib.unified_diff(before.get(name,b'').decode().splitlines(keepends=True),
                    payload.decode().splitlines(keepends=True),fromfile='before/'+name,tofile='after/'+name))
    with patch.open('x',encoding='utf-8') as stream:
        stream.writelines(delta)
    preflight = json.loads((OUTPUT/'answer_contract_linux_preflight.json').read_text())
    limits = preflight['current_rates']
    single_call_quota = (Decimal(308192)*Decimal(limits['input_per_million'])+
                         Decimal(limits['max_output_tokens'])*Decimal(limits['output_per_million']))/1_000_000*26
    result = {'checked_at':datetime.now(timezone.utc).isoformat(),'saved_proof_replay':parity,
        'all_26_saved_submissions_unchanged':True,'native_table_recovery':table_results,
        'protected_and_index_metadata_checked':checked,'metadata_changes':metadata_changes,
        'scorer_sha256':scorer_hash,'budget':budget,'canonical_ledger_unchanged':True,
        'source_changes':changes,'source_after_sha256':file_hash(snapshot),'implementation_patch_sha256':file_hash(patch),
        'single_attempt_proposal':{'questions':26,'maximum_physical_calls':26,'byte_cap':300000,
            'all_first_request_bodies_fit':all(row['body_bytes']<=300000 for row in preflight['prompt_costs']),
            'worst_quota_dollars':str(single_call_quota),'fits_verified_allowance':single_call_quota<=Decimal(budget['remaining_working_dollars']),
            'original_two_attempt_protocol_unchanged':True,'new_protocol_freeze_required':True,'paid_authorized':False},
        'new_paid_inference_calls':0,'gold_answers_read':False,'independent_accuracy_measured':False,
        'gpu_allocated':False,'indexes_rebuilt':0,'windows_workers_stopped':'not confirmed',
        'git_status':subprocess.check_output(['git','status','--short'],cwd=ROOT,text=True)}
    with receipt.open('x',encoding='utf-8') as stream:
        json.dump(result,stream,indent=2,ensure_ascii=False)
    print(json.dumps({key:value for key,value in result.items() if key not in ('native_table_recovery','saved_proof_replay','git_status')},indent=2))


if __name__=='__main__':
    run()
