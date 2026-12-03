"""One explicit receipt-reconciled recovery of the secondary call-bound failure.

No labels are read. Successful predictions and scientific settings are immutable.
Run once with 'prepare', then run the original step6_confirmation.py run command.
"""
from datetime import datetime, timezone
from decimal import Decimal
import json
from pathlib import Path
import sys

ROOT=Path('E:/WattBot2026');sys.path.insert(0,str(ROOT))
from wattbot.api_budget import SharedBudget
from wattbot.common import digest,file_hash
from wattbot.storage import save

OUT=ROOT/'outputs/research/backbone_duel_20261114';RUN=OUT/'confirmation'

def prepare():
    target=RUN/'request_bound_recovery.json'
    assert not target.exists(), 'Recovery already prepared; do not repeat'
    ledger=ROOT/'outputs/research/backbone_api_budget/global_budget.json'
    data=json.loads(ledger.read_text());budget=SharedBudget.for_workspace(ROOT)
    assert data['max_calls']==1536
    assert len(data['entries'])+sum(e['calls'] for e in data['legacy'])==1536
    assert all(e['status']=='completed' for e in data['entries'])
    for e in data['entries']:
        request=json.loads((ledger.parent/f"request-{e['number']:04d}.json").read_text())
        response=json.loads((ledger.parent/f"response-{e['number']:04d}.json").read_text())
        assert digest(request)==e['request_hash']
        assert Decimal(str(response['usage']['cost']))==Decimal(e['actual_cost'])
    auth_path=RUN/'live_authorization.json';auth=json.loads(auth_path.read_text())
    changes={p:{'before':sha,'after':file_hash(Path(p))} for p,sha in auth['source_hashes'].items() if file_hash(Path(p))!=sha}
    assert list(changes)==[str(ROOT/'wattbot/api_budget.py')]
    failed=RUN/'live/paperqa_source_native/questions/q342.json'
    record=json.loads(failed.read_text())
    assert record['status']=='execution_error' and record['error']=='Native PaperQA operational status: fail'
    successful={str(p.relative_to(RUN)):file_hash(p) for p in (RUN/'live').glob('*/questions/*.json') if json.loads(p.read_text())['status'] in {'answer','abstain'}}
    assert len(successful)==37
    preserved=RUN/'q342_paperqa_request_bound_execution_error.json'
    assert not preserved.exists()
    receipt={'created_at':datetime.now(timezone.utc).isoformat(),
        'cause':'1536 aggregate physical requests including 36 legacy calls; pre-dispatch request-count rejection, not dollar exhaustion',
        'ledger_before_sha256':file_hash(ledger),'before':budget.receipt(),
        'reconciled_provider_receipts':len(data['entries']),'unresolved_requests':0,
        'source_changes':changes,'successful_prediction_sha256':successful,
        'preserved_failed_attempt':preserved.name,'failed_attempt_sha256':file_hash(failed),
        'retry':'One operational retry of q342 PaperQA only; all original charges retained. Native settings, sample, order, prompts, models, timeout and indexes unchanged. No confirmation labels read.',
        'scientific_configuration_digest':json.loads((RUN/'run_configuration.json').read_text())['configuration_digest']}
    save(RUN/'live_authorization.before_request_bound_recovery.json',auth)
    budget.amend_call_bound(4096,'User-authorized resume after reconciled secondary call-bound failure; native summary fanout exceeded estimate; $1.80 working / $2 hard dollar caps unchanged')
    for p,item in changes.items():auth['source_hashes'][p]=item['after']
    save(auth_path,auth)
    budget.authorize_fidelity(auth_path,RUN/'protocol.json')
    failed.replace(preserved)
    assert file_hash(preserved)==receipt['failed_attempt_sha256']
    receipt['after']=budget.receipt();save(target,receipt)
    print('RECOVERY_READY',json.dumps(receipt['after']))

if __name__=='__main__':
    assert len(sys.argv)==2 and sys.argv[1]=='prepare'
    prepare()
