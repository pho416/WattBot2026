"""The final configuration (configs/pipeline.json) and its link to the submitted run."""
import hashlib
import json

import pytest

from wattbot.pipeline import config as pc

# The submitted run used profile "candidate_v2", fingerprint 7c9078d4…; the profile was renamed "final" on 2026-12-21.
# The fingerprint covers the profile name, so it changed; the resolved configuration without the name is unchanged:
SUBMITTED_CONTENT_SHA256 = 'c15bbc51c3a486efab6e340df2cd357d92fd3b6c72c5a76bdea3dbd406838a47'


def content_sha(eff):
    body = {k: v for k, v in eff.items() if k not in ('fingerprint', 'profile')}
    return hashlib.sha256(json.dumps(body, sort_keys=True, ensure_ascii=False, default=str).encode()).hexdigest()


def test_registry_matches_live_code():
    pc.validate_live_matches_registry()


def test_final_profile_is_the_submitted_configuration_under_a_new_name():
    eff = pc.resolve_effective_config('final')
    assert content_sha(eff) == SUBMITTED_CONTENT_SHA256
    assert eff['fingerprint'][:8] == 'fcd6d7be'
    assert eff['planner_repair_mode'] == 'live_p1' and eff['verifier_mode'] == 'on'
    assert eff['packer_mode'] == 'on' and eff['source_local_mode'] == 'on' and 'slot_mode' not in eff


def test_only_the_final_profile_exists():
    assert list(pc.load_registry()['profiles']) == ['final']
    with pytest.raises(pc.ConfigDriftError):
        pc.resolve_effective_config('candidate_v2')


def test_p1_planner_is_an_explicit_experimental_switch():
    base = pc.resolve_effective_config('final', repair_mode='historical')
    chal = pc.resolve_effective_config('final', 'P1', repair_mode='historical')   # P1 cannot be combined with live P1 repair
    assert base['planner_preset_status'] == 'FROZEN_BASELINE'
    assert chal['planner_preset_status'] == 'EXPERIMENTAL' and 'challenger_notice' in chal and chal['fingerprint'] != base['fingerprint']
