"""Cross-platform credential checks; every key is synthetic."""
from types import SimpleNamespace
from pathlib import Path
import json
import stat

import pytest
from wattbot import credential_security as security
from wattbot.contracts import ContractError

SID = 'S-1-5-21-1-2-3-1001'
OWNER_SID = 'S-1-5-21-1-2-3-1000'
READER_SID = 'S-1-5-21-1-2-3-1002'


def acl():
    return {'current': SID, 'owner': SID, 'rules': [
        {'sid': SID, 'type': 'Allow', 'rights': 2032127},
        {'sid': 'S-1-5-18', 'type': 'Allow', 'rights': 2032127},
        {'sid': 'S-1-5-32-544', 'type': 'Allow', 'rights': 2032127}]}


def trusted_acl(**overrides):
    value = {'current': READER_SID, 'owner': OWNER_SID, 'protected': True, 'rules': [
        {'sid': OWNER_SID, 'type': 'Allow', 'rights': 2032127},
        {'sid': 'S-1-5-18', 'type': 'Allow', 'rights': 2032127},
        {'sid': 'S-1-5-32-544', 'type': 'Allow', 'rights': 2032127},
        {'sid': READER_SID, 'type': 'Allow', 'rights': 1179785}]}
    value.update(overrides)
    return value


def trusted_config(path, **overrides):
    value = {'schema': 1, 'credential_path': str(path.resolve()),
             'owner_sid': OWNER_SID, 'trusted_reader_sid': READER_SID}
    value.update(overrides)
    config_path = path.parent / security.TRUSTED_READER_CONFIG
    config_path.parent.mkdir(parents=True, exist_ok=True)
    config_path.write_text(json.dumps(value), encoding='utf-8')
    return config_path


def test_windows_owner_and_privileged_acl_pass():
    security.validate_windows_acl(acl())


def test_trusted_reader_opt_in_accepts_only_configured_read_identity():
    security.validate_windows_trusted_reader_acl(trusted_acl(), {
        'owner_sid': OWNER_SID, 'trusted_reader_sid': READER_SID})
    security.validate_windows_trusted_reader_acl(trusted_acl(current=OWNER_SID), {
        'owner_sid': OWNER_SID, 'trusted_reader_sid': READER_SID})


@pytest.mark.parametrize('sid', ['S-1-1-0', 'S-1-5-11', 'S-1-5-32-545',
                                 'S-1-5-21-1-2-3-9999'])
def test_trusted_reader_rejects_every_unconfigured_principal(sid):
    data = trusted_acl()
    data['rules'].append({'sid': sid, 'type': 'Allow', 'rights': 1})
    with pytest.raises(ContractError, match='trusted-reader ACL grants another principal'):
        security.validate_windows_trusted_reader_acl(data, {
            'owner_sid': OWNER_SID, 'trusted_reader_sid': READER_SID})


@pytest.mark.parametrize('extra_rights', [2, 6, 256, 2032127, 524288])
def test_trusted_reader_rejects_write_modify_full_control_and_take_ownership(extra_rights):
    data = trusted_acl()
    data['rules'][-1]['rights'] |= extra_rights
    with pytest.raises(ContractError, match='non-read permissions'):
        security.validate_windows_trusted_reader_acl(data, {
            'owner_sid': OWNER_SID, 'trusted_reader_sid': READER_SID})


@pytest.mark.parametrize('change', ['wrong_owner', 'untrusted_current', 'unprotected', 'deny', 'missing_reader', 'bad_sid'])
def test_trusted_reader_requires_verified_owner_and_complete_protected_acl(change):
    data = trusted_acl()
    if change == 'wrong_owner':
        data['owner'] = SID
    elif change == 'untrusted_current':
        data['current'] = SID
    elif change == 'unprotected':
        data['protected'] = False
    elif change == 'deny':
        data['rules'].append({'sid': READER_SID, 'type': 'Deny', 'rights': 1})
    elif change == 'missing_reader':
        data['rules'] = data['rules'][:-1]
    else:
        data['current'] = 'not-a-sid'
    with pytest.raises(ContractError, match='trusted-reader'):
        security.validate_windows_trusted_reader_acl(data, {
            'owner_sid': OWNER_SID, 'trusted_reader_sid': READER_SID})


def test_trusted_reader_configuration_is_path_bound_and_fail_closed(tmp_path, monkeypatch):
    path = tmp_path / '.env.openrouter'
    path.write_text('synthetic only\n', encoding='utf-8')
    trusted_config(path)
    monkeypatch.setattr(security, 'os', SimpleNamespace(name='nt', path=security.os.path))
    monkeypatch.setattr(security, 'windows_acl', lambda _path: trusted_acl())
    security.validate_credential_file(path)
    trusted_config(path, credential_path=str(tmp_path / 'other.env'))
    with pytest.raises(ContractError, match='trusted-reader credential policy'):
        security.validate_credential_file(path)


@pytest.mark.parametrize('change', ['missing', 'malformed', 'wrong_owner', 'wrong_reader'])
def test_trusted_reader_bad_or_unavailable_configuration_rejects(tmp_path, monkeypatch, change):
    path = tmp_path / '.env.openrouter'
    path.write_text('synthetic only\n', encoding='utf-8')
    if change == 'malformed':
        config_path = trusted_config(path)
        config_path.write_text('{', encoding='utf-8')
    elif change == 'wrong_owner':
        trusted_config(path, owner_sid=SID)
    elif change == 'wrong_reader':
        trusted_config(path, trusted_reader_sid=SID)
    monkeypatch.setattr(security, 'os', SimpleNamespace(name='nt', path=security.os.path))
    monkeypatch.setattr(security, 'windows_acl', lambda _path: trusted_acl())
    with pytest.raises(ContractError):
        security.validate_credential_file(path)


def test_windows_owner_rights_ace_is_scoped_to_verified_current_owner():
    data = acl()
    data['rules'].append({'sid': 'S-1-3-4', 'type': 'Allow', 'rights': 2032127})
    security.validate_windows_acl(data)
    data['owner'] = 'S-1-5-18'
    with pytest.raises(ContractError, match='owner-only'):
        security.validate_windows_acl(data)


@pytest.mark.parametrize('sid', ['S-1-1-0', 'S-1-5-11', 'S-1-5-32-545', SID + '9'])
def test_windows_broad_or_foreign_grants_rejected(sid):
    data = acl()
    data['rules'].append({'sid': sid, 'type': 'Allow', 'rights': 1})
    with pytest.raises(ContractError, match='owner-only'):
        security.validate_windows_acl(data)


@pytest.mark.parametrize('change', ['owner', 'empty', 'unknown_ace', 'missing_read'])
def test_windows_missing_or_ambiguous_identity_fails_closed(change):
    data = acl()
    if change == 'owner':
        data['owner'] = 'S-1-5-18'
    elif change == 'empty':
        data['rules'] = []
    elif change == 'unknown_ace':
        data['rules'][0]['type'] = 'Unknown'
    else:
        data['rules'][0]['rights'] = 2
    with pytest.raises(ContractError, match='owner-only'):
        security.validate_windows_acl(data)


@pytest.mark.parametrize('platform,mode,owner,passes', [
    ('posix', 0o600, 7, True), ('posix', 0o644, 7, False),
    ('posix', 0o600, 8, False), ('nt', 0o666, 7, True)])
def test_platform_dispatch_retains_posix_mode_and_uid_checks(monkeypatch, platform, mode, owner, passes):
    path = SimpleNamespace(lstat=lambda: SimpleNamespace(st_mode=stat.S_IFREG | mode, st_uid=owner))
    # Patch only the module's os binding; do not change global pathlib behavior.
    monkeypatch.setattr(security, 'os', SimpleNamespace(name=platform, getuid=lambda: 7))
    monkeypatch.setattr(security, 'windows_acl', lambda p: acl())
    if passes:
        security.validate_credential_file(path)
    else:
        with pytest.raises(ContractError, match='owner-only'):
            security.validate_credential_file(path)


def test_windows_security_query_failure_is_not_a_posix_fallback(monkeypatch):
    path = SimpleNamespace(lstat=lambda: SimpleNamespace(st_mode=stat.S_IFREG | 0o600, st_uid=7))
    monkeypatch.setattr(security, 'os', SimpleNamespace(name='nt'))
    def failure(p):
        raise ContractError('ACL unavailable')
    monkeypatch.setattr(security, 'windows_acl', failure)
    with pytest.raises(ContractError, match='ACL unavailable'):
        security.validate_credential_file(path)


def test_reparse_file_rejected_before_reading_acl(monkeypatch):
    path = SimpleNamespace(lstat=lambda: SimpleNamespace(st_mode=stat.S_IFREG | 0o600, st_file_attributes=0x400))
    with pytest.raises(ContractError, match='reparse'):
        security.validate_credential_file(path)


def test_native_handles_released_before_windows_temporary_cleanup():
    from wattbot.submission_run import close_native_store
    calls = []
    store = SimpleNamespace(_executor=SimpleNamespace(shutdown=lambda **kw: calls.append(kw)),
                            _kv=SimpleNamespace(close=lambda: calls.append('kv')),
                            _vectors=SimpleNamespace(close=lambda: calls.append('vec')),
                            _bm25=object())
    close_native_store(SimpleNamespace(store=store))
    assert calls == [{'wait': True}, 'kv', 'vec']
    assert store._kv is store._vectors is store._bm25 is None
