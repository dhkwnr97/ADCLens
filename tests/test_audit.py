from pathlib import Path

import pytest

from adclens.audit import pilot
from adclens.ingest import inventory, parse_dar, read_adc

BOOK = Path("Ref_gitrepo/ADCNet-main/data.xlsx")


def test_changed_workbook_blocked(tmp_path):
    f = tmp_path / "data.xlsx"
    f.write_bytes(b"bad")
    with pytest.raises(ValueError, match="SHA"):
        read_adc(f)


def test_dar_preserves_ranges():
    assert parse_dar("3.0–4.0") == (3, 4)
    for value in ["1:3", "-1", "4-2", "NaN", "3 mg", "inf"]:
        with pytest.raises(ValueError):
            parse_dar(value)


def test_changed_missing_and_undeclared_files(tmp_path):
    f = tmp_path / "manifest.tsv"
    f.write_text("relative_path\tsha256\nmissing\tx\nchanged\ty\n")
    (tmp_path / "changed").write_text("z")
    (tmp_path / "test.lnk").write_bytes(b"not a source")
    records = inventory(tmp_path)
    assert {r["path"]: r["status"] for r in records} == {
        "missing": "missing",
        "changed": "mismatch",
        "manifest.tsv": "unverified",
        "test.lnk": "shortcut",
    }


@pytest.mark.skipif(not BOOK.exists(), reason="user-provided workbook")
def test_pinned_full_reference():
    rows = read_adc(BOOK)
    result = pilot(rows)
    assert result["keys"] == {"distinct": 415, "repeated": 19, "mixed": 2}
    assert [r["count"] for r in result["grids"].values()] == [422, 442, 665]
    assert result["grids"]["raw"]["antigens"] == [280, 129, 10, 3]
    assert [d["brier"] for d in result["splits"].values()] == [
        [0.235957, 0.14452, 0.149323, 0.173011, 0.14375],
        [0.239099, 0.154228, 0.197328, 0.185334, 0.163839],
        [0.239231, 0.166397, 0.16764, 0.174171, 0.161359],
        [0.242323, 0.176324, 0.217072, 0.187505, 0.184081],
        [0.249658, 0.185517, 0.185517, 0.197174, 0.189719],
    ]
