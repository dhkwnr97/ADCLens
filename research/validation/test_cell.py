import pytest

from .cell import SOURCE, audit


def test_changed_study(tmp_path):
    p = tmp_path / "example.xml"
    p.write_bytes(b"x")
    with pytest.raises(ValueError):
        audit(p)


@pytest.mark.skipif(not SOURCE.exists(), reason="local study XML")
def test_reference_contrasts():
    _, result = audit()
    rows = {r["sample"]: r for r in result["rows"]}
    assert len(rows) == 12
    assert rows["Topotecan"]["ratio"] == pytest.approx(275 / 8)
    assert rows["Topotecan"]["published"] == 34
    assert rows["SN-38"]["ratio"] == pytest.approx(100)
    assert not rows["SN-38"]["agrees_at_printed_precision"]
