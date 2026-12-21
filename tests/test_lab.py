import io
import json
import zipfile

import pytest

from adclens.experiment import template
from adclens.lab import create_app


@pytest.mark.parametrize("kind", ["potency", "dar"])
def test_browser_report_private(kind):
    app = create_app()
    c = app.test_client()
    home = c.get("/")
    assert home.status_code == 200
    assert '<html lang="en">' in home.text
    assert "Choose workbook" in home.text and "No file selected" in home.text
    assert "script-src 'self'" in home.headers["Content-Security-Policy"]
    assert "textContent" in c.get("/workbook.js").text
    assert "Cell-based potency" in home.text and "DAR retention" in home.text
    assert c.get(f"/template/{kind}").data[:2] == b"PK"
    assert c.post("/review/" + kind, headers={"Origin": "https://example.org"}).status_code == 403
    res = c.post(
        "/review/" + kind, data={"file": (io.BytesIO(template(kind, True)), "example.xlsx")}
    )
    assert res.status_code == 200 and "Sample-A" in res.text
    assert '<html lang="en">' in res.text
    assert "3 independent experiments" in res.text
    assert ("95% confidence interval" if kind == "potency" else "Observed range") in res.text
    assert res.headers["Cache-Control"] == "no-store"
    path = res.headers["X-Report"]
    assert app.test_client().get(path).status_code == 404
    z = zipfile.ZipFile(io.BytesIO(c.get(path).data))
    assert {"report.html", "result.json", "summary.xlsx"} == set(z.namelist())
    assert json.loads(z.read("result.json"))["groups"][0]["n"] == 3


def test_bad_file_and_host_blocked():
    c = create_app().test_client()
    assert c.get("/", headers={"Host": "example.org"}).status_code == 400
    assert c.post("/review/dar", data={"file": (io.BytesIO(b"no"), "x.xlsx")}).status_code == 400


@pytest.mark.parametrize("kind", ["potency", "dar"])
def test_example_provenance_survives_upload_and_both_exports(kind):
    from openpyxl import load_workbook

    c = create_app().test_client()
    blob = template(kind, True)
    res = c.post("/review/" + kind, data={"file": (io.BytesIO(blob), "mine.xlsx")})
    assert "synthetic data" in res.text
    z = zipfile.ZipFile(io.BytesIO(c.get(res.headers["X-Report"]).data))
    d = json.loads(z.read("result.json"))
    assert d["demo"] is True
    assert d["value_unit"] == ("nM" if kind == "potency" else "DAR")
    assert d["ratio_unit"] == "fold" if kind == "potency" else d["ratio_unit"] == "fraction"
    m = load_workbook(io.BytesIO(z.read("summary.xlsx")))["Metadata"]
    assert dict(m.values)["sha256"] == d["sha256"]
    assert dict(m.values)["demo"] is True
    assert "synthetic data" in z.read("report.html").decode()


def test_reject_mixture_of_demo_and_user_study():
    from openpyxl import load_workbook

    from adclens.lab import analyze_book

    w = load_workbook(io.BytesIO(template("dar", True)))
    w.active["A2"] = "MyStudy"
    f = io.BytesIO()
    w.save(f)
    with pytest.raises(ValueError, match="DEMO"):
        analyze_book(f.getvalue(), "dar")


def test_comparison_plot_coordinates_and_no_synthetic_label_in_real_data():
    from openpyxl import load_workbook

    for kind in ("potency", "dar"):
        w = load_workbook(io.BytesIO(template(kind, True)))
        for row in w.active["A"][1:]:
            row.value = "Project"
        if kind == "dar":
            w.active["H2"] = 0
            w.active["H3"] = 5
        f = io.BytesIO()
        w.save(f)
        f.seek(0)
        c = create_app().test_client()
        res = c.post("/review/" + kind, data={"file": (f, "own.xlsx")})
        assert res.status_code == 200
        assert "synthetic data" not in res.text
        assert res.text.count('class="observation"') == 3
        assert 'class="baseline"' in res.text
        assert 'class="estimate"' in res.text
        assert ("exceeds its initial value" in res.text) == (kind == "dar")


def test_show_interval_edge_close_to_one():
    from openpyxl import load_workbook

    w = load_workbook(io.BytesIO(template("potency", True)))
    for i in (2, 3, 4):
        w.active[f"J{i}"] = 1
        w.active[f"L{i}"] = 1 + i / 10000
        w.active[f"M{i}"] = "nM"
    f = io.BytesIO()
    w.save(f)
    f.seek(0)
    c = create_app().test_client()
    res = c.post("/review/potency", data={"file": (f, "ratios.xlsx")})
    assert "1.0003×" in res.text and "1.00005" in res.text
