import pytest

from .whim import ARCHIVE, audit, run


def test_repeat_is_not_a_new_animal():
    row = [1, None, 2, None, None, None, None, 4, 2, 8, None, 0]
    assert audit([row, row[:-1] + [1]])["animals"] == 1
    with pytest.raises(ValueError):
        audit([row, row])


@pytest.mark.skipif(not ARCHIVE.exists(), reason="Local source archive required")
def test_external_counts():
    report = run()
    assert report["matches_caption_n"]
    assert report["animals"] == 36
    assert report["arithmetic_matches"] == report["visits"] == 355
    assert report["animals_with_incomplete_followup"] == 1
