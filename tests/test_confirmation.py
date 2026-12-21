from pathlib import Path

import pytest

from adclens.confirmation import confirmation, parse_row


def test_rounded_mean_not_overwritten():
    rows = parse_row("X (pM) 10 ± 2 31 ± 3 3 6 ± 2 0.6 12 ± 1 1.2", 1)
    assert len(rows) == 3
    assert rows[0]["control_nM"] == 0.01 and rows[0]["reported_rr"] == 3
    assert rows[0]["ratio_of_printed_means"] == 3.1
    assert rows[-1]["transporter"] == "ABCC1"


def test_gi50_unit_required():
    with pytest.raises(ValueError):
        parse_row("X 1 2 3", 2)


PDF = Path("data/raw/PubChem/AID2061167/cdr-9-2.pdf")


@pytest.mark.skipif(not PDF.exists(), reason="local study PDF")
def test_published_table(tmp_path):
    result = confirmation(PDF, tmp_path)
    assert result["compounds"] == 13 and result["contrasts"] == 39
    assert result["unit_counts"] == {"nM": 11, "pM": 1, "μM": 1}
