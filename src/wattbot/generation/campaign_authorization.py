"""Append-only grants anchored to an unchanged campaign and accounting journal."""
from copy import deepcopy
import json
import os
from pathlib import Path
import tempfile

from wattbot.generation.api_budget import money
from wattbot.common import digest, file_hash
from wattbot.contracts import ContractError
from wattbot.storage import run_lock, save

IMPLEMENTATION_FILES = ('campaign_authorization.py', 'run_budget.py', 'api_budget.py', 'submission_run.py')


def immutable_save(path, value):
    """Publish a complete fsynced file without overwriting an existing grant."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        if json.loads(path.read_text()) != value:
            raise ContractError('Conflicting immutable authorization')
        return
    fd, temporary = tempfile.mkstemp(dir=path.parent, prefix='.grant-')
    try:
        with os.fdopen(fd, 'w') as stream:
            json.dump(value, stream, ensure_ascii=False, indent=2)
            stream.flush()
            os.fsync(stream.fileno())
        try:
            os.link(temporary, path)
        except FileExistsError:
            if json.loads(path.read_text()) != value:
                raise ContractError('Conflicting immutable authorization') from None
        descriptor = os.open(path.parent, os.O_RDONLY)
        try:
            os.fsync(descriptor)
        finally:
            os.close(descriptor)
    finally:
        os.unlink(temporary)


def run_binding(output, protocol):
    return {'output': str(Path(output).resolve()), 'protocol_sha256': file_hash(Path(output) / 'protocol.json'),
            'question_ids': protocol['question_ids'],
            'permitted_candidates': [protocol['native_tag'], protocol['scientific_tag']],
            'maximum_physical_requests': protocol['forecast']['maximum_physical_requests'],
            'cohort': protocol['cohort']}


def campaign_state(root, authorization, expected_hash, *, proposed_index=None, allow_uncommitted=False):
    """Validate every immutable link, original ledger prefix and liability receipt."""
    root, authorization = Path(root).resolve(), Path(authorization).resolve()
    if file_hash(authorization) != expected_hash:
        raise ContractError('Original campaign authorization changed')
    original = json.loads(authorization.read_text())
    identifier = original.get('campaign_id', '')
    if not identifier.replace('_', '').isalnum():
        raise ContractError('Invalid campaign identity')
    if (original.get('authorized') is not True or original.get('confirmation_source') != 'explicit_user_confirmation'
            or not original.get('confirmation') or original.get('workspace') != str(root)
            or [original.get(k) for k in ('working_cap', 'hard_cap', 'reserve')] != ['2.50', '3.00', '0.50']
            or original.get('maximum_physical_requests') != 1280
            or len(original.get('runs', {})) != 2
            or sorted(v['cohort'] for v in original['runs'].values()) != ['full', 'smoke']
            or sum(v['maximum_physical_requests'] for v in original['runs'].values()) != 1280
            or any(len(v['question_ids']) != (3 if v['cohort'] == 'smoke' else 317) for v in original['runs'].values())):
        raise ContractError('Original campaign contract changed')
    directory = root / 'outputs/research/backbone_api_budget/allocations' / ('campaign_' + identifier)
    head = directory / 'amendments.json'
    effective, grants, liabilities = deepcopy(original), {}, {}
    previous = expected_hash
    index = proposed_index if proposed_index is not None else (json.loads(head.read_text()) if head.exists() else {'original_sha256': expected_hash, 'records': []})
    if index.get('original_sha256') != expected_hash or not isinstance(index.get('records'), list):
        raise ContractError('Campaign amendment anchor changed')
    expected_files = {f'{i:04d}-{sha}.json' for i, sha in enumerate(index['records'], 1)}
    actual_files = {p.name for p in (directory / 'amendments').glob('*.json')}
    if not allow_uncommitted and actual_files != expected_files:
        raise ContractError('Uncommitted or removed campaign amendment; apply recovery before dispatch')
    journal = json.loads((directory / 'global_budget.json').read_text()) if index['records'] else None
    for sequence, checksum in enumerate(index['records'], 1):
        path = directory / 'amendments' / f'{sequence:04d}-{checksum}.json'
        if not path.is_file() or file_hash(path) != checksum:
            raise ContractError('Missing or tampered campaign amendment')
        record = json.loads(path.read_text())
        if (record.get('previous_sha256') != previous or record.get('sequence') != sequence
                or record.get('campaign_id') != identifier or record.get('original_sha256') != expected_hash
                or record.get('authorized') is not True or record.get('confirmation_source') != 'explicit_user_confirmation'
                or not record.get('confirmation') or record.get('working_cap') != '2.50'
                or record.get('hard_cap') != '3.00' or record.get('reserve') != '0.50'):
            raise ContractError('Invalid campaign amendment chain')
        prefix = record['journal_prefix']
        if (journal.get('authorization_sha256') != expected_hash or len(journal['entries']) < prefix['count']
                or digest(journal['entries'][:prefix['count']]) != prefix['sha256']):
            raise ContractError('Original campaign accounting prefix changed')
        run_id, binding = record['run_id'], record['binding']
        if run_id in effective['runs']:
            raise ContractError('Duplicate campaign run authorization')
        if (binding['cohort'] != 'smoke' or binding['question_ids'] != ['q222', 'q243', 'q133']
                or binding['maximum_physical_requests'] != 12):
            raise ContractError('Amendment authorizes only the bounded smoke')
        output = Path(binding['output']).resolve()
        if not output.is_relative_to(root / 'outputs/runs'):
            raise ContractError('Amendment output outside canonical runs')
        protocol = json.loads((output / 'protocol.json').read_text())
        if (protocol.get('run_id') != run_id or protocol.get('profile') != 'candidate'
                or binding != run_binding(output, protocol)):
            raise ContractError('Amended run protocol changed')
        allowed_sources = {str(root / 'wattbot' / name) for name in IMPLEMENTATION_FILES}
        if set(record['implementation_sources']) != allowed_sources:
            raise ContractError('Amendment may pin only canonical accounting implementation')
        revision = record.get('policy_revision')
        if revision:
            revised_path = output / 'policy.accounting-revision.json'
            old_policy = json.loads(Path(protocol['policy']).read_text())
            expected_policy = dict(old_policy, source_hashes=dict(old_policy['source_hashes'], **record['implementation_sources']))
            if (revision['path'] != str(revised_path) or file_hash(revised_path) != revision['sha256']
                    or json.loads(revised_path.read_text()) != expected_policy):
                raise ContractError('Amended accounting policy changed')
        for liability in record['liabilities']:
            ledger = Path(liability['ledger']).resolve()
            if (not ledger.is_relative_to(root / 'outputs/research/backbone_api_budget')
                    or ledger == directory / 'global_budget.json' or file_hash(ledger) != liability['ledger_sha256']):
                raise ContractError('Historical liability ledger changed')
            entries = json.loads(ledger.read_text())['entries']
            number = liability['number']
            if type(number) is not int or not 1 <= number <= len(entries):
                raise ContractError('Invalid historical liability identity')
            entry = entries[number - 1]
            key = (str(ledger), number)
            if key in liabilities:
                raise ContractError('Duplicate historical liability')
            if (entry.get('number') != number or entry['status'] != 'uncertain' or digest(entry) != liability['entry_sha256']
                    or money(liability['amount']) != money(entry['reservation_dollars'])):
                raise ContractError('Historical uncertain liability changed')
            liabilities[key] = money(liability['amount'])
        effective['runs'][run_id] = binding
        grants[run_id] = record
        previous = checksum
    return {'original': original, 'effective': effective, 'grants': grants,
            'liability': sum(liabilities.values(), money('0')), 'head_sha256': previous,
            'liability_requests': len(liabilities), 'directory': directory, 'index': index}


def append_campaign_amendment(root, authorization, expected_hash, output, confirmation, liabilities=()):
    """Apply an exact grant idempotently under the canonical accounting lock."""
    root, output = Path(root).resolve(), Path(output).resolve()
    canonical = root / 'outputs/research/backbone_api_budget'
    with run_lock(canonical):
        state = campaign_state(root, authorization, expected_hash, allow_uncommitted=True)
        protocol = json.loads((output / 'protocol.json').read_text())
        run_id = protocol['run_id']
        if (protocol.get('profile') != 'candidate' or protocol.get('cohort') != 'smoke'
                or protocol.get('question_ids') != ['q222', 'q243', 'q133']
                or protocol['forecast']['maximum_physical_requests'] != 12 or not confirmation):
            raise ContractError('Amendment authorizes only the bounded smoke')
        refs = []
        for path, number in liabilities:
            path = Path(path).resolve()
            entry = json.loads(path.read_text())['entries'][number - 1]
            refs.append({'ledger': str(path), 'ledger_sha256': file_hash(path), 'number': number,
                         'entry_sha256': digest(entry), 'amount': entry['reservation_dollars']})
        refs.sort(key=lambda r: (r['ledger'], r['number']))
        keys = [(ref['ledger'], ref['number']) for ref in refs]
        if len(keys) != len(set(keys)):
            raise ContractError('Duplicate historical liability')
        for ref in refs:
            entry = json.loads(Path(ref['ledger']).read_text())['entries'][ref['number'] - 1]
            if entry['status'] != 'uncertain':
                raise ContractError('Historical uncertain liability required')
        sources = {str(root / 'wattbot' / name): file_hash(root / 'wattbot' / name) for name in IMPLEMENTATION_FILES}
        revision = None
        if protocol.get('policy'):
            policy = json.loads(Path(protocol['policy']).read_text())
            revised_policy = dict(policy, source_hashes=dict(policy['source_hashes'], **sources))
            revised_path = output / 'policy.accounting-revision.json'
            immutable_save(revised_path, revised_policy)
            revision = {'path': str(revised_path), 'sha256': file_hash(revised_path)}
        if run_id in state['grants']:
            prior = state['grants'][run_id]
            if (prior['binding'] != run_binding(output, protocol) or prior['liabilities'] != refs
                    or prior['implementation_sources'] != sources or prior['confirmation'] != confirmation):
                raise ContractError('Conflicting duplicate amendment')
            return state['head_sha256']
        if run_id in state['effective']['runs']:
            raise ContractError('Duplicate original run authorization')
        data = json.loads((state['directory'] / 'global_budget.json').read_text())
        if any(e['status'] != 'completed' for e in data['entries']):
            raise ContractError('Unknown/failed campaign charge; cannot amend')
        sequence = len(state['index']['records']) + 1
        record = {'schema': 1, 'authorized': True, 'confirmation_source': 'explicit_user_confirmation',
            'confirmation': confirmation, 'campaign_id': state['original']['campaign_id'],
            'original_sha256': expected_hash, 'previous_sha256': state['head_sha256'], 'sequence': sequence,
            'working_cap': '2.50', 'hard_cap': '3.00', 'reserve': '0.50', 'run_id': run_id,
            'binding': run_binding(output, protocol), 'implementation_sources': sources, 'policy_revision': revision, 'liabilities': refs,
            'journal_prefix': {'count': len(data['entries']), 'sha256': digest(data['entries'])}}
        # Validate the proposed chain before publishing its atomic head. Orphaned
        # complete records can be reused after a crash, never treated as active.
        import hashlib
        checksum = hashlib.sha256(json.dumps(record, ensure_ascii=False, indent=2).encode()).hexdigest()
        path = state['directory'] / 'amendments' / f'{sequence:04d}-{checksum}.json'
        immutable_save(path, record)
        index = dict(state['index'], records=state['index']['records'] + [checksum])
        campaign_state(root, authorization, expected_hash, proposed_index=index)
        head = state['directory'] / 'amendments.json'
        save(head, index)
        descriptor = os.open(head.parent, os.O_RDONLY)
        try:
            os.fsync(descriptor)
        finally:
            os.close(descriptor)
        return checksum


def runtime_protocol(root, output):
    """Keep prepared protocol/run identity immutable; pin only accounting edits."""
    root, output = Path(root).resolve(), Path(output).resolve()
    protocol = json.loads((output / 'protocol.json').read_text())
    authorization = output / 'authorization.amended.json'
    if authorization.exists():
        approval = json.loads(authorization.read_text())
        state = campaign_state(root, approval['campaign_authorization'], approval['campaign_authorization_sha256'])
        record = state['grants'].get(protocol['run_id'])
        if record is None or approval.get('campaign_amendment_sha256') != state['head_sha256']:
            raise ContractError('Unrecognized active campaign amendment')
        protocol['source_hashes'] = dict(protocol.get('source_hashes', {}), **record['implementation_sources'])
        if record.get('policy_revision'):
            revision = record['policy_revision']
            protocol['policy'] = revision['path']
            protocol['policy_sha256'] = revision['sha256']
            protocol['source_hashes'][revision['path']] = revision['sha256']
        protocol['campaign_amendment_sha256'] = state['head_sha256']
        protocol['compatibility_digest'] = digest([protocol.get('compatibility_digest'), state['head_sha256']])
    return protocol


def authorize_campaign_smoke(root, output, original_authorization, expected_hash, confirmation, liabilities=()):
    """Create an immutable amended run approval, preserving prepared run files."""
    root, output = Path(root).resolve(), Path(output).resolve()
    protocol = json.loads((output / 'protocol.json').read_text())
    permitted = {str(root / 'wattbot' / name) for name in IMPLEMENTATION_FILES}
    for path, checksum in protocol.get('source_hashes', {}).items():
        if path not in permitted and file_hash(Path(path)) != checksum:
            raise ContractError('Non-accounting frozen source changed')
    head = append_campaign_amendment(root, original_authorization, expected_hash, output, confirmation, liabilities)
    state = campaign_state(root, original_authorization, expected_hash)
    approval = json.loads((output / 'authorization.template.json').read_text())
    approval.update(authorized=True, confirmation_source='explicit_user_confirmation', confirmation=confirmation,
                    working_cap='2.50', hard_cap='3.00', reserve='0.50', budget_mode='progressive_campaign',
                    campaign_id=state['original']['campaign_id'], campaign_authorization=str(Path(original_authorization).resolve()),
                    campaign_authorization_sha256=expected_hash, campaign_amendment_sha256=head,
                    note='Amended smoke only; no full inference authorization.')
    path = output / 'authorization.amended.json'
    immutable_save(path, approval)
    return path
