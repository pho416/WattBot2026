import pytest
from wattbot.common import reference_ids


def test_reference_ids():
    assert reference_ids("['Patterson2021', 'jegham2025', 'patterson2021']") == ["jegham2025", "patterson2021"]
    assert reference_ids('["amazon2023"]') == ["amazon2023"]
    assert reference_ids("  luccioni2025c ") == ["luccioni2025c"]
    assert reference_ids("is_blank") == []
    with pytest.raises(ValueError):
        reference_ids("[__import__('os').system('bad')]")

