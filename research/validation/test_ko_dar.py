"""Run with python -m pytest research/validation from the repository root."""

from decimal import Decimal

import pytest

from research.validation.ko_dar import SOURCE, audit, compare, extract


def test_pin_before_parsing():
    with pytest.raises(ValueError, match="Unreviewed"):
        extract(b"not XML")


def test_percentage_and_precision():
    result = compare(Decimal("4.0"), Decimal("3.0"), Decimal("75.0"))
    assert result["matches_at_table_precision"]
    assert result["inside_envelope"]
    assert result["difference_pp"] == 0


@pytest.mark.skipif(not SOURCE.exists(), reason="Local Ko article XML unavailable")
def test_published_pairs():
    _, report = audit(SOURCE.read_bytes())
    checks = report["checks"]
    assert [(c["sample"], c["baseline"], c["day7"]) for c in checks] == [
        ("T-N-F lower baseline", 1.5, 1.6),
        ("T-N-F higher baseline", 3.5, 3.4),
        ("T-C-F", 3.0, 2.0),
    ]
    assert [c["table3_percent"] for c in checks] == [101.4, 101.4, 65.6]
    assert [c["workspace_percent"] for c in checks] == pytest.approx(
        [1600 / 15, 3400 / 35, 200 / 3]
    )
    assert [c["inside_envelope"] for c in checks] == [True, False, True]
    assert not any(c["matches_at_table_precision"] for c in checks)
