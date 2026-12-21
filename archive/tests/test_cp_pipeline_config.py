import copy, csv, json, os
import pytest
from pathlib import Path
from wattbot.pipeline import config as pc

# Historical registry with the frozen_cp and candidate_v2 profiles (configs/pipeline.json now holds only 'final').
ARCHIVED_REGISTRY = Path(__file__).resolve().parents[1] / 'candidates' / 'authoritative_pipeline_20261201.json'
_load = pc.load_registry


@pytest.fixture(autouse=True)
def archived_registry(monkeypatch):
    monkeypatch.setattr(pc, 'load_registry', lambda path=ARCHIVED_REGISTRY: _load(path))

GATE3 = 'outputs/research/stage17_finalization/stage17_20261126/gate3_ind_val_60q/ledger_validate.json'


def test_registry_matches_live_code():
    pc.validate_live_matches_registry()


def test_p0_request_matches_historical_gate3_planner_requests():
    if not (os.path.exists(GATE3) and os.path.exists('data/raw/train_QA.csv')):
        pytest.skip('historical Gate 3 artifacts not present')
    from wattbot.common import digest
    from wattbot_research.cp_p0_contract import PLANNER_PRESETS, build_planner_request
    tr = {r['id']: r for r in csv.DictReader(open('data/raw/train_QA.csv', encoding='utf-8-sig'))}
    entries = [e for e in json.load(open(GATE3))['entries'] if e['arm_id'] == 'unified_stage17_planner']
    assert len(entries) == 60 and all(e['max_tokens'] == 256 for e in entries)
    assert all(digest(build_planner_request(e['model_id'], tr[e['question_id']]['question'], PLANNER_PRESETS['P0'])) == e['request_sha256'] for e in entries)


def test_frozen_cp_and_candidate_v2_differ_only_by_the_six_challenger_components():
    a, b = pc.resolve_effective_config('frozen_cp'), pc.resolve_effective_config('candidate_v2')
    assert set(pc.effective_config_diff(a, b)) == {'scope_v2', 'e5_tolerance', 'layer2_citation_lock', 'planner_repair_live_p1', 'deterministic_verifier', 'packer_query_top1', 'source_local_recovery'}
    assert all(b['components'][c]['status'] == 'ACTIVE_CHALLENGER' for c in ('scope_v2', 'e5_tolerance', 'layer2_citation_lock', 'planner_repair_live_p1', 'deterministic_verifier', 'packer_query_top1', 'source_local_recovery'))
    assert pc.resolve_effective_config('candidate_v2', verifier_mode='off', packer_mode='off', source_local_mode='off')['fingerprint'][:8] == '33cff655'   # verifier-disabled == pre-verifier candidate_v2
    assert pc.resolve_effective_config('candidate_v2')['fingerprint'][:8] == '7c9078d4' and pc.resolve_effective_config('candidate_v2', source_local_mode='off')['fingerprint'][:8] == '3d8eeab7' and pc.resolve_effective_config('candidate_v2', packer_mode='off', source_local_mode='off')['fingerprint'][:8] == 'f3f26fd1'
    assert a.get('planner_repair_mode', 'historical') == 'historical' and b['planner_repair_mode'] == 'live_p1' and a['fingerprint'][:8] == '96e80359'
    # explicit override reproduces the previous candidate_v2 configuration; frozen_cp stays on the historical repair
    assert pc.resolve_effective_config('candidate_v2', repair_mode='historical', verifier_mode='off', packer_mode='off', source_local_mode='off')['fingerprint'][:8] == '2f811e3f'
    assert a['fingerprint'] != b['fingerprint'] and a['planner_preset'] == b['planner_preset'] == 'P0'


def test_p1_is_an_explicit_experimental_challenger_not_the_baseline():
    base, chal = pc.resolve_effective_config('frozen_cp'), pc.resolve_effective_config('frozen_cp', 'P1')
    assert base['planner_preset_status'] == 'FROZEN_BASELINE' and 'challenger_notice' not in base
    assert chal['planner_preset_status'] == 'EXPERIMENTAL' and 'challenger_notice' in chal and chal['fingerprint'] != base['fingerprint']


def test_override_protection():
    with pytest.raises(pc.ConfigDriftError):
        pc.resolve_effective_config('native_candidate')
    with pytest.raises(pc.ConfigDriftError):
        pc.resolve_effective_config('frozen_cp', 'P2')
    reg = copy.deepcopy(pc.load_registry()); reg['expected_live']['planner_presets']['P0']['max_tokens'] = 512
    with pytest.raises(pc.ConfigDriftError, match='P0'):
        pc.validate_live_matches_registry(reg)
    live = copy.deepcopy(pc.live_values()); live['b5_fusion_depth'] = 100
    with pytest.raises(pc.ConfigDriftError, match='b5_fusion_depth'):
        pc.validate_live_matches_registry(live=live)


def test_registry_statuses_are_from_the_vocabulary_and_promotion_is_never_implicit():
    reg = pc.load_registry(); vocab = set(reg['status_vocabulary'])
    assert all(c['status'] in vocab for c in reg['components'].values())
    assert reg['components']['planner_p0']['status'] == 'FROZEN_BASELINE'
    assert reg['components']['planner_p1_live_preset']['status'] == 'EXPERIMENTAL'
    assert reg['components']['planner_routing_historical']['status'] == 'UNVERIFIED'
    assert reg['profiles']['frozen_cp']['default_repair_mode'] == 'historical' and reg['profiles']['candidate_v2']['default_repair_mode'] == 'live_p1'
    assert all(reg['components'][c]['status'] != 'PROMOTED' for c in reg['profiles']['candidate_v2']['components'])
