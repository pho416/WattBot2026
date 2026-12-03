import copy
import hashlib
import json
from pathlib import Path
from unittest.mock import patch
import pytest
from repro.stage14_gave.native_integration_v6 import auto_enrich_v6, enrich_or_fallback, SOURCE_KEYS

ROOT = Path(__file__).parents[1]
BASE = ROOT/'outputs/research/stage14_raster_visual_understanding/structural_first_20261126'

def fixtures():
    body=json.loads((BASE/'auto_q565_baseline_body.json').read_text())
    selected=json.loads((BASE/'auto_q565_selection.json').read_text())['selected']
    receipt=json.loads((BASE/'auto_q565_gave_receipt.json').read_text())
    config={'model_revision':receipt['model_revision'], 'fixture':'historical-q565', 'prompt_sha256':receipt['prompt_sha256']}
    receipt['source']={k:selected[k] for k in SOURCE_KEYS}
    receipt['extraction_config']=config
    return body, selected, receipt, config, BASE/'auto_q565_selected.png'

def run(body, selected, receipt, config, image, fallback=False):
    with patch('repro.stage14_gave.native_integration_v6.source_candidates', return_value=[selected]):
        return (enrich_or_fallback if fallback else auto_enrich_v6)(body, [], ROOT, receipt, image, expected_config=config)

def test_valid_receipt_enriches_exact_request():
    body, selected, receipt, config, image=fixtures()
    result=run(body, selected, receipt, config, image)
    after=copy.deepcopy(result['body']); after['messages'][1]['content']=body['messages'][1]['content']
    assert after == body and result['body'] != body and not result['dispatch_performed']

def test_mismatch_and_incomplete_fail_closed():
    body, selected, receipt, config, image=fixtures()
    for key, value in [('image_sha256','0'*64), ('source',{**receipt['source'], 'page':99}),
                       ('eos',False), ('extraction_config',{'wrong':True}), ('evidence_json',{}),
                       ('reconciled_evidence', {'answer':42})]:
        bad=copy.deepcopy(receipt); bad[key]=value
        with pytest.raises(ValueError): run(body, selected, bad, config, image)
        result=run(body, selected, bad, config, image, True)
        assert result['status']=='fallback' and result['body']==body and result['body'] is not body

def test_wrong_raster_rejected(tmp_path):
    body, selected, receipt, config, image=fixtures()
    fake=tmp_path/'wrong.png'; fake.write_bytes(b'wrong')
    with pytest.raises(ValueError, match='authenticated'): run(body, selected, receipt, config, fake)
