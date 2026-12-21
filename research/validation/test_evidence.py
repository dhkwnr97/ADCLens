from decimal import Decimal

import pytest

from .evidence import PINS, ROOT, delta, linkage, sec


def test_signed_percentage_points():
    assert delta("", "", "", "", "", "99.8%", "99.4%")["change_percentage_points"] == Decimal(
        "-0.4"
    )
    for bad in ["NaN", "101%", "-0.1%"]:
        with pytest.raises(ValueError):
            delta("", "", "", "", "", bad, "1%")


@pytest.mark.skipif(
    not all((ROOT / f"{p}.1.xml").exists() for p in PINS), reason="Local PMC sources required"
)
def test_pinned_reports():
    assert [str(r["change_percentage_points"]) for r in sec()] == ["-0.4", "-0.3", "2.2", "1.4"]
    assert [r["lysosomal_evidence"] for r in linkage()] == ["Unresolved", "LAMP1 imaging (Fig. 2)"]
