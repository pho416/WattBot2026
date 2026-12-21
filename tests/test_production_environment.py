"""Production uses the preserved native dynamic-code cache, not a remote fallback."""
import os
import sys

import pytest

from wattbot.contracts import ContractError
from wattbot.native.production_run import configure_native_environment


def test_missing_local_cache_blocks_download(tmp_path):
    with pytest.raises(ContractError, match='no implicit download'):
        configure_native_environment(tmp_path)


def test_native_cache_paths_set_before_import(tmp_path, monkeypatch):
    cache = tmp_path / 'data/phase2/models/hf_native'
    (cache / 'hub').mkdir(parents=True)
    (cache / 'modules').mkdir()
    monkeypatch.delitem(sys.modules, 'transformers', raising=False)
    for key in ('HF_HOME', 'HF_HUB_CACHE', 'HF_MODULES_CACHE', 'HF_HUB_OFFLINE',
                'TRANSFORMERS_OFFLINE', 'HF_HUB_DISABLE_TELEMETRY', 'CUDA_VISIBLE_DEVICES',
                'LITELLM_LOCAL_MODEL_COST_MAP', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS', 'TOKENIZERS_PARALLELISM'):
        monkeypatch.setenv(key, 'synthetic-prior')
    settings = configure_native_environment(tmp_path)
    assert settings['HF_HUB_CACHE'] == str(cache / 'hub')
    assert os.environ['HF_MODULES_CACHE'] == str(cache / 'modules')
    assert os.environ['HF_HUB_OFFLINE'] == '1' and os.environ['CUDA_VISIBLE_DEVICES'] == ''
