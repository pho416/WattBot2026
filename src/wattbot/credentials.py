"""Fail-closed local credential ownership checks on POSIX and Windows."""
import base64
import json
import os
from pathlib import Path
import re
import stat
import subprocess

from wattbot.contracts import ContractError


TRUSTED_READER_CONFIG = Path('.codex/credential_access.local.json')
_TRUSTED_READ_RIGHTS = 0x120089  # Read data/EA/attributes, READ_CONTROL, Synchronize
_REQUIRED_READER_RIGHTS = 0x100001  # Read data and Synchronize
_SID_PATTERN = re.compile(r'^S-1-(?:0|[1-9][0-9]*)(?:-(?:0|[1-9][0-9]*))+$')


def windows_acl(path):
    """Ask the Windows security APIs through the system PowerShell runtime.

    Only path/identity/ACL metadata crosses the subprocess boundary; never key
    contents. No external package, locale-sensitive icacls text or shell parsing.
    """
    encoded_path = base64.b64encode(str(Path(path).absolute()).encode('utf-8')).decode('ascii')
    script = """$ErrorActionPreference='Stop'
$p=[Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('PATH64'))
$acl=Get-Acl -LiteralPath $p
$sid=[Security.Principal.SecurityIdentifier]
$rules=@($acl.GetAccessRules($true,$true,$sid) | ForEach-Object {
    @{sid=$_.IdentityReference.Value;type=$_.AccessControlType.ToString();rights=[long]$_.FileSystemRights}
})
@{current=[Security.Principal.WindowsIdentity]::GetCurrent().User.Value;
owner=$acl.GetOwner($sid).Value;protected=$acl.AreAccessRulesProtected;rules=$rules} | ConvertTo-Json -Depth 4 -Compress
""".replace('PATH64', encoded_path)
    executable = Path(os.environ.get('SystemRoot', r'C:\Windows')) / 'System32/WindowsPowerShell/v1.0/powershell.exe'
    try:
        result = subprocess.run([str(executable), '-NoProfile', '-NonInteractive', '-EncodedCommand',
            base64.b64encode(script.encode('utf-16le')).decode('ascii')],
            capture_output=True, timeout=15, check=True)
        return json.loads(result.stdout.decode('utf-8-sig'))
    except (OSError, subprocess.SubprocessError, ValueError, UnicodeError):
        raise ContractError('Cannot verify Windows credential ownership/ACL; no provider access') from None


def validate_windows_acl(acl):
    current, owner, rules = acl.get('current'), acl.get('owner'), acl.get('rules')
    if (not isinstance(current, str) or not current.startswith('S-1-5-21-') or
            owner != current or not isinstance(rules, list) or not rules):
        raise ContractError('OpenRouter credential must be owner-only: Windows owner/ACL invalid')
    # SYSTEM and Administrators have the same privileged override capability as
    # root on POSIX. OWNER RIGHTS (S-1-3-4) applies only to the already-verified
    # object owner above; no ordinary group or unrelated user may receive grants.
    permitted = {current, 'S-1-5-18', 'S-1-5-32-544', 'S-1-3-4'}
    user_can_read = False
    for rule in rules:
        if not isinstance(rule, dict) or rule.get('type') not in {'Allow', 'Deny'}:
            raise ContractError('OpenRouter credential must be owner-only: unknown Windows ACE')
        if rule['type'] == 'Allow':
            if rule.get('sid') not in permitted or not isinstance(rule.get('rights'), int):
                raise ContractError('OpenRouter credential must be owner-only: Windows ACL grants another principal')
            # Some Windows ACLs grant the current object owner through the
            # OWNER RIGHTS SID instead of a concrete user SID. Owner identity
            # was checked above, so this grant is equivalent for this object.
            user_can_read |= rule['sid'] in {current, 'S-1-3-4'} and bool(rule['rights'] & 1)
    if not user_can_read:
        raise ContractError('OpenRouter credential must be owner-only: owner read grant missing')


def _valid_sid(value):
    if not isinstance(value, str) or not _SID_PATTERN.fullmatch(value):
        return False
    parts = value[4:].split('-')
    try:
        authority, *subauthorities = (int(part) for part in parts)
    except ValueError:
        return False
    return (authority <= 0xFFFFFFFFFFFF and 1 <= len(subauthorities) <= 15 and
            all(part <= 0xFFFFFFFF for part in subauthorities))


def _trusted_reader_configuration(path):
    """Load the explicitly opted-in, path-bound local reader policy."""
    config_path = Path(path).absolute().parent / TRUSTED_READER_CONFIG
    try:
        metadata = config_path.lstat()
    except FileNotFoundError:
        raise
    except OSError:
        raise ContractError('Cannot verify trusted-reader credential policy; no provider access') from None
    try:
        if (not stat.S_ISREG(metadata.st_mode) or
                getattr(metadata, 'st_file_attributes', 0) & 0x400):
            raise ValueError
        config = json.loads(config_path.read_text(encoding='utf-8'))
        if (not isinstance(config, dict) or set(config) != {
                'schema', 'credential_path', 'owner_sid', 'trusted_reader_sid'} or
                type(config.get('schema')) is not int or config['schema'] != 1 or
                not isinstance(config.get('credential_path'), str) or
                not _valid_sid(config.get('owner_sid')) or
                not _valid_sid(config.get('trusted_reader_sid'))):
            raise ValueError
        configured_path = Path(config['credential_path']).resolve(strict=True)
        expected_path = Path(path).resolve(strict=True)
        if (os.path.normcase(str(configured_path)) != os.path.normcase(str(expected_path)) or
                config['owner_sid'] == config['trusted_reader_sid']):
            raise ValueError
        return config
    except (OSError, ValueError, TypeError, json.JSONDecodeError):
        raise ContractError('Cannot verify trusted-reader credential policy; no provider access') from None


def validate_windows_trusted_reader_acl(acl, config):
    """Validate a single configured non-owner reader against the full DACL."""
    current, owner, rules = acl.get('current'), acl.get('owner'), acl.get('rules')
    trusted_owner, reader = config['owner_sid'], config['trusted_reader_sid']
    if (not _valid_sid(current) or not _valid_sid(owner) or owner != trusted_owner or
            current not in {owner, reader} or owner == reader or acl.get('protected') is not True or
            not isinstance(rules, list) or not rules):
        raise ContractError('OpenRouter credential trusted-reader owner/ACL invalid')

    privileged = {owner, 'S-1-5-18', 'S-1-5-32-544', 'S-1-3-4'}
    reader_rights = 0
    for rule in rules:
        if (not isinstance(rule, dict) or rule.get('type') != 'Allow' or
                not _valid_sid(rule.get('sid')) or type(rule.get('rights')) is not int or
                rule['rights'] <= 0):
            raise ContractError('OpenRouter credential trusted-reader ACL has an unknown or deny ACE')
        sid, rights = rule['sid'], rule['rights']
        if sid == reader:
            if rights & ~_TRUSTED_READ_RIGHTS:
                raise ContractError('OpenRouter trusted reader has non-read permissions')
            reader_rights |= rights
        elif sid in privileged:
            # Preserve the existing owner, SYSTEM, Administrators and
            # OWNER RIGHTS treatment; no other principal is implicitly trusted.
            continue
        else:
            raise ContractError('OpenRouter credential trusted-reader ACL grants another principal')
    if reader_rights & _REQUIRED_READER_RIGHTS != _REQUIRED_READER_RIGHTS:
        raise ContractError('OpenRouter credential trusted-reader read grant missing')


def validate_credential_file(path):
    details = path.lstat()
    if (not stat.S_ISREG(details.st_mode) or
            getattr(details, 'st_file_attributes', 0) & 0x400):
        raise ContractError('OpenRouter credential must be owner-only and regular; no links/reparse points')
    if os.name == 'nt':
        acl = windows_acl(path)
        try:
            validate_windows_acl(acl)
        except ContractError as owner_error:
            try:
                config = _trusted_reader_configuration(path)
            except FileNotFoundError:
                raise owner_error
            try:
                validate_windows_trusted_reader_acl(acl, config)
            except ContractError:
                raise
    elif os.name == 'posix':
        if details.st_uid != os.getuid() or stat.S_IMODE(details.st_mode) & 0o077:
            raise ContractError('OpenRouter credential must be owner-only and regular')
    else:
        raise ContractError('Unsupported credential security platform; no provider access')
