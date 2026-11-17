"""Strict pilot caps and historical prefix protection; no provider calls."""
from decimal import Decimal
import importlib.util
from pathlib import Path

import pytest
from wattbot.contracts import ContractError

path=Path(__file__).resolve().parents[1]/'outputs/research/round2b_paired_pilot/pilot.py'
spec=importlib.util.spec_from_file_location('paired_pilot_guard',path)
module=importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def test_physical_ceiling_and_reserve():
    baseline={'entries':[],'legacy':[]}
    approval={'candidates':['B'],'question_ids':['q']}
    data={'entries':[{'candidate':'B','question_id':'q','reservation_dollars':'.02'} for index in range(12)],'legacy':[]}
    assert len(module.check_scope(data,baseline,approval))==12
    with pytest.raises(ContractError,match='physical'):
        module.check_scope(data,baseline,approval,Decimal('.001'))
    data['entries']=data['entries'][:10]
    with pytest.raises(ContractError,match='exposure'):
        module.check_scope(data,baseline,approval,Decimal('.101'))


def test_history_and_unknown_writer_are_not_reset():
    baseline={'entries':[{'old':'history'}],'legacy':[]}
    approval={'candidates':['B'],'question_ids':['q']}
    with pytest.raises(ContractError,match='Historical'):
        module.check_scope({'entries':[],'legacy':[]},baseline,approval)
    with pytest.raises(ContractError,match='concurrent'):
        module.check_scope({'entries':[{'old':'history'},{'candidate':'other','question_id':'q','reservation_dollars':'.01'}],
            'legacy':[]},baseline,approval)
