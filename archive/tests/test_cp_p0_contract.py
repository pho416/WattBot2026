import pytest
from wattbot_research.cp_p0_contract import PLANNER_PRESETS, build_planner_request, parse_planner_content
from wattbot.generation.planner import PLANNER_PRESETS as OLD_PRESETS, build_planner_request as old_request, parse_planner_content as old_parse


def test_p0_request_is_exact_historical_contract():
    new=build_planner_request('deepseek/deepseek-v4.1-flash-1017','A synthetic question?',PLANNER_PRESETS['P0'])
    old=old_request('deepseek/deepseek-v4.1-flash-1017','A synthetic question?',OLD_PRESETS['P0'])
    assert new==old and new['max_tokens']==256 and 'reasoning' not in new


@pytest.mark.parametrize('content,finish',[('["query one", 42, "query three"]','stop'),('', 'length'),('not json','stop'),('["one","two","three","four"]','stop'),('["complete"]','length')])
def test_p0_parser_preserves_historical_outcome(content,finish):
    assert parse_planner_content(content,'synthetic?',finish,PLANNER_PRESETS['P0'])==old_parse(content,'synthetic?',finish,OLD_PRESETS['P0'])
