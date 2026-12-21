import io

import pytest
from openpyxl import load_workbook

from adclens.experiment import paired, read_sheet, template


@pytest.mark.parametrize("kind", ["potency", "dar"])
def test_english_workbook_headers_and_instructions(kind):
    book = load_workbook(io.BytesIO(template(kind)))
    assert book.sheetnames == ["Data", "Instructions"]
    assert book["Data"]["A1"].value == "Study ID"
    assert book["Data"]["D1"].value == ("Cell background" if kind == "potency" else "Matrix")
    assert book["Data"]["G1"].value == ("Endpoint" if kind == "potency" else "Initial DAR (0 h)")
    assert "For research use only" in book["Instructions"]["A1"].value


def test_paired_log_interval_matches_independent_calculation():
    data = read_sheet(template("potency", True), "potency")
    result = paired(data, "potency")
    r = result[0]
    assert r["ratio"] == pytest.approx(2)
    assert r["low"] == pytest.approx(0.3574621235894744)
    assert r["high"] == pytest.approx(11.18999674660295)
    assert r["n"] == 3 and r["direction"] == "uncertain"
    assert paired(data[:1], "potency")[0]["low"] is None


def test_no_duplicate_units_mixing_or_technical_replication():
    data = read_sheet(template("potency", True), "potency")
    with pytest.raises(ValueError):
        paired(data + [data[0]], "potency")
    for change in [
        dict(test_unit="mg"),
        dict(test_value="<1"),
        dict(control_value=0),
        dict(test_value="NaN"),
        dict(endpoint="activity"),
        dict(hours=-1),
    ]:
        with pytest.raises(ValueError):
            paired([{**data[0], **change}], "potency")
    assert len(paired([data[0], {**data[1], "hours": 36}], "potency")) == 2
    assert len(paired([data[0], {**data[1], "endpoint": "EC50"}], "potency")) == 2


def test_dar_is_retention_and_zero_is_measured():
    data = read_sheet(template("dar", True), "dar")
    data[0]["test_value"] = 0
    r = paired(data, "dar")[0]
    assert r["n"] == 3 and r["ratio"] == pytest.approx((0 + 0.8 + 1) / 3)
    assert r["low"] is None
    assert r["direction"] == "descriptive"


def test_reject_formula_cells():
    b = load_workbook(io.BytesIO(template("potency", True)))
    b.active["A2"] = "=1+1"
    f = io.BytesIO()
    b.save(f)
    with pytest.raises(ValueError):
        read_sheet(f.getvalue(), "potency")


def test_extreme_interval_fails_closed_and_roundoff_does_not_create_direction():
    data = read_sheet(template("potency", True), "potency")
    for i, r in enumerate(data):
        r.update(
            control_value=1e-50 if i else 1e50, test_value=1e50 if i else 1e-50, test_unit="nM"
        )
    with pytest.raises(ValueError, match="confidence interval"):
        paired(data, "potency")
    for i, r in enumerate(data):
        r.update(
            control_value=0.1,
            test_value=[0.1, 0.1, 100.00000000000001][i],
            test_unit="pM" if i == 2 else "nM",
        )
    assert paired(data, "potency")[0]["direction"] == "descriptive"


def test_sheet_cannot_silently_skip_last_rows():
    import zipfile

    stream = io.BytesIO()
    with (
        zipfile.ZipFile(io.BytesIO(template("dar", True))) as src,
        zipfile.ZipFile(stream, "w") as dest,
    ):
        for name in src.namelist():
            body = src.read(name)
            if name == "xl/worksheets/sheet1.xml":
                body = body.replace(b"A1:H4", b"A1:H2")
            dest.writestr(name, body)
    assert len(read_sheet(stream.getvalue(), "dar")) == 3


def test_dar_is_mean_of_paired_fractions_not_ratio_of_means():
    data = read_sheet(template("dar", True), "dar")
    data[0].update(control_value=1, test_value=0)
    data[1].update(control_value=8, test_value=10)
    result = paired(data[:2], "dar")[0]
    assert result["ratio"] == pytest.approx(0.625)
    assert result["maximum"] == 1.25


def test_log_interval_matches_scipy_and_is_reciprocal():
    import numpy as np
    from scipy.stats import ttest_1samp

    data = read_sheet(template("potency", True), "potency")
    for n in (3, 7, 31):
        values = np.random.default_rng(n).lognormal(mean=0.6, sigma=0.2, size=n)
        rows = [
            dict(data[0], experiment_id=str(i), control_value=1, test_value=x)
            for i, x in enumerate(values)
        ]
        r = paired(rows, "potency")[0]
        inv = paired(
            [dict(row, control_value=row["test_value"], test_value=1) for row in rows], "potency"
        )[0]
        assert [r["low"], r["high"]] == pytest.approx(
            np.exp(ttest_1samp(np.log(values), 0).confidence_interval())
        )
        assert [inv["low"], inv["ratio"], inv["high"]] == pytest.approx(
            [1 / r["high"], 1 / r["ratio"], 1 / r["low"]]
        )


@pytest.mark.parametrize(
    "kind,col,fmt", [("dar", "H2", "0%"), ("potency", "J2", "0.00%"), ("dar", "E2", "yyyy-mm-dd")]
)
def test_no_format_induced_changes_in_measurements(kind, col, fmt):
    w = load_workbook(io.BytesIO(template(kind, True)))
    w.active[col] = 0.75
    w.active[col].number_format = fmt
    f = io.BytesIO()
    w.save(f)
    with pytest.raises(ValueError, match="Row 2"):
        read_sheet(f.getvalue(), kind)


@pytest.mark.parametrize(
    "key,marker",
    [
        ("study", "null"),
        ("control_id", "N/A"),
        ("experiment_id", "missing"),
        ("protocol", "unknown"),
    ],
)
def test_missing_sentinel_cannot_merge_conditions(key, marker):
    data = read_sheet(template("potency", True), "potency")
    data[0][key] = marker
    with pytest.raises(ValueError, match="Row 2"):
        paired(data, "potency")


def test_equal_physical_concentrations_have_ratio_one():
    data = read_sheet(template("potency", True), "potency")
    for row in data:
        row.update(control_value=0.009, test_value=9, test_unit="pM")
    assert paired(data, "potency")[0]["ratio"] == 1


@pytest.mark.parametrize("field,fmt", [("G2", '"<"0.0'), ("A2", "0000")])
def test_ambiguous_custom_excel_format_rejected(field, fmt):
    w = load_workbook(io.BytesIO(template("dar", True)))
    w.active[field] = 1
    w.active[field].number_format = fmt
    f = io.BytesIO()
    w.save(f)
    with pytest.raises(ValueError, match="Row 2"):
        read_sheet(f.getvalue(), "dar")
