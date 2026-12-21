import copy
import pytest
from wattbot.evidence.post_packer.prompt_placement import relocate_post_cue_evidence

def test_relocation_preserves_every_character_and_messages():
    req = {'messages': [{'role': 'system', 'content': 'system'}, {'role': 'user', 'content': 'context\n\nJSON Answer:\n\n[ref_id=a]\nevidence\n[/ref_id=a]'}], 'temperature': 0}
    original = copy.deepcopy(req)
    out = relocate_post_cue_evidence(req)
    assert out['messages'][1]['content'] == 'context\n\n\n\n[ref_id=a]\nevidence\n[/ref_id=a]\n\nJSON Answer:'
    assert out['messages'][0] == req['messages'][0] and out['temperature'] == 0
    assert req == original
    assert relocate_post_cue_evidence(out) == out

def test_rejects_unrecognized_suffix_or_ambiguous_cue():
    for s in ('JSON Answer: unexpected', 'JSON Answer: JSON Answer:'):
        with pytest.raises(ValueError):
            relocate_post_cue_evidence({'messages': [{}, {'content': s}]})


def test_raster_source_attributes_are_preserved():
    s = "JSON Answer:\n\n[ref_id=a; source_type=raster_figure; page=6]\nimage\n[/ref_id=a]"
    result = relocate_post_cue_evidence({"messages": [{}, {"content": s}]})
    assert "[ref_id=a; source_type=raster_figure; page=6]" in result["messages"][1]["content"]
