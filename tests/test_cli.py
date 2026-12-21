import json
from pathlib import Path

import pytest

from adclens.cli import main
from adclens.report import analyze, inputs

FILE = Path("examples/candidates.tsv")


def test_analyze_masking_and_trace(tmp_path):
    out = tmp_path / "results"
    assert main(["analyze", "--input", str(FILE), "--out", str(out)]) == 0
    rows = json.loads((out / "report.json").read_text())["records"]
    assert len(rows) == 3
    assert all(r["prediction"] is None and "MODEL_NOT_VALIDATED" in r["reasons"] for r in rows)
    assert rows[1]["dar_low"] == 2 and rows[1]["dar_high"] == 4
    assert "ACDEFGHIK" not in (out / "report.html").read_text(encoding="utf-8")
    assert (out / "run_manifest.json").exists()
    assert main(["analyze", "--input", str(FILE), "--out", str(out)]) == 2


def test_invalid_row_number(tmp_path):
    bad = tmp_path / "data.tsv"
    bad.write_text(FILE.read_text().replace("2-4", "4mg"))
    with pytest.raises(ValueError, match="row 3"):
        inputs(bad)
    assert main(["analyze", "--input", str(bad), "--out", str(tmp_path / "bad")]) == 2


def test_fasta_crosswalk(tmp_path):
    f = tmp_path / "seq.fasta"
    f.write_text(">A|VH\nACDEFGHIK\n>A|VL\nVQWMMA\n")
    t = tmp_path / "a.tsv"
    t.write_text("ab_id\tantigen_id\tlinker_smiles\tpayload_smiles\tdar_raw\nA\tAG\tCC\tO\t1\n")
    assert inputs(t, f)[0]["vh"] == "ACDEFGHIK"
    f.write_text(">A|VH\nACDEFGHIK\n")
    with pytest.raises(ValueError):
        inputs(t, f)


def test_offline_query_support(tmp_path):
    book = Path("Ref_gitrepo/ADCNet-main/data.xlsx")
    if not book.exists():
        pytest.skip("local reference")
    from adclens.ingest import read_adc

    r = read_adc(book)[0]
    t = tmp_path / "q.tsv"
    t.write_text(
        "ab_id\tantigen_id\tlinker_smiles\tpayload_smiles\tdar_raw\tvh\tvl\nA\tAG\t"
        + r.linker
        + "\t"
        + r.payload
        + "\t2\t"
        + "".join(r.vh.split())
        + "\t"
        + "".join(r.vl.split())
        + "\n"
    )
    result = analyze(t, tmp_path / "out", reference=book)
    assert result["records"][0]["joint_n"] >= 1
