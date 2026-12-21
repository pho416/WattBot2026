from __future__ import annotations
import json
from pathlib import Path
from decimal import Decimal
P=Path("outputs/research")

from experiments.model_probe_v1.consensus_policy import (
    DEFAULT_NUMERIC_TOL,
    answers_match,
    cluster_votes,
    extract_grounded_citations,
    select_e5_vote,
    should_run_layer2_citation_lock,
)


def test_default_tol_merges_q009_and_separates_q183():
    assert DEFAULT_NUMERIC_TOL == 0.002
    # q009 valid numeric cluster: 0.167% diff <= 0.2%
    assert answers_match("119.5", "119.3") is True
    assert answers_match("119.5", "[117,129]") is False
    # q183/q052 precision boundary: 0.241% diff > 0.2%
    assert answers_match("2.9", "2.907") is False
    # zero & boolean safety
    assert answers_match("0", "0.0") is True
    assert answers_match("0", "0.0001") is False
    assert answers_match("0", "1") is False


def test_complete_link_blocks_chaining():
    # 100.0 vs 100.15 (0.15%) <= 0.2%, 100.15 vs 100.30 (0.15%) <= 0.2%,
    # but 100.0 vs 100.30 (0.30%) > 0.2% -> must NOT chain into one cluster.
    clusters = cluster_votes(["100.0", "100.15", "100.30"], tol=0.002)
    assert len(clusters) == 2
    assert clusters[0]["indices"] == [0, 1]
    assert clusters[1]["indices"] == [2]


def test_select_e5_vote_q009_flow():
    # 3 samples: 119.5 and 119.3 form a 2-vote cluster, not yet 3 -> CONTINUE
    res3 = select_e5_vote(["119.5", "119.3", "[117,129]"])
    assert res3["decision"] == "CONTINUE"
    assert res3["selected_index"] is None
    assert res3["clusters"][0]["indices"] == [0, 1]

    # Sample 4 lands on 119.4 -> 3-vote quorum reached, picks earliest member (index 0)
    res4 = select_e5_vote(["119.5", "119.3", "[117,129]", "119.4"])
    assert res4["decision"] == "STOP_QUORUM"
    assert res4["selected_index"] == 0
    assert res4["stopped_at"] == 4

    # 5 samples with no 3-vote cluster -> fallback to sample 1 (index 0)
    res5 = select_e5_vote(["119.5", "119.3", "[117,129]", "[117,129]", "123.5"])
    assert res5["decision"] == "FALLBACK_SAMPLE_1"
    assert res5["selected_index"] == 0
    assert res5["stopped_at"] == 5


def test_layer2_trigger_handles_stringified_refs_and_grounding():
    # Stringified Python list (actual format returned by parse_native_answer)
    parsed_multi = {
        "answer_value": "100000",
        "ref_id": "['agl2025', 'glc2025']",
    }
    assert should_run_layer2_citation_lock(parsed_multi) is True

    # Wrapper dict with grounding.kept
    wrapped_multi = {
        "answer_value": "4",
        "citations": "['gao2025', 'morrison2025']",
        "grounding": {"status": "grounded", "kept": ["gao2025", "morrison2025"]},
    }
    assert should_run_layer2_citation_lock(wrapped_multi) is True

    # Single citation -> skip Layer 2
    single = {
        "answer_value": "2.907",
        "ref_id": "['luccioni2024']",
        "grounding": {"status": "grounded", "kept": ["luccioni2024"]},
    }
    assert should_run_layer2_citation_lock(single) is False

    # Duplicate single citation -> deduplicated to 1 -> skip Layer 2
    dup = {"answer_value": "4", "ref_id": "['gao2025', 'gao2025']"}
    assert extract_grounded_citations(dup) == ["gao2025"]
    assert should_run_layer2_citation_lock(dup) is False

    # Abstention (q061) -> skip Layer 2 even if noisy refs exist
    na_resp = {
        "answer_value": "is_blank",
        "ref_id": "is_blank",
        "grounding": {"status": "na_blanked", "kept": []},
    }
    assert should_run_layer2_citation_lock(na_resp) is False

def test_default_tolerance_and_zero_and_historical_002():
    assert answers_match('119.5','119.3') and not answers_match('2.9','2.907')
    assert not answers_match('0','1e-15') and answers_match('0','0.0')
    data=json.loads((P/'cp_full60_stability_prep_20261128/STABILITY_59_F1_RESULTS.json').read_text())
    baseline=json.loads((P/'e5_aggregation_audit_20261129/E5_BASELINE_REPRODUCTION.json').read_text());idx={p['question_id']:p['selected_index']-1 for p in baseline['actual_prefixes']};counts=[0,0,0]
    for q in data['questions']:
        old=q['samples'][idx[q['question_id']]];new=q['samples'][select_e5_vote(q['samples'])['selected_index']];d=Decimal(str(new['official_score']))-Decimal(str(old['official_score']));counts[0 if d>0 else 1 if d==0 else 2]+=1
    assert counts==[0,59,0]

def test_stringified_grounding():
    q={'answer_value':'100000','ref_id':"['agl2025', 'glc2025']"}
    assert should_run_layer2_citation_lock(q)
    assert should_run_layer2_citation_lock({'answer_value':'1','citations':'["a", "b"]'})
    assert not should_run_layer2_citation_lock(q,{'kept':['a']})
    assert not should_run_layer2_citation_lock(q,{'status':'na_blanked','kept':['a','b']})
