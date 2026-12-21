"""Loopback-only Excel review. No remote endpoints, analytics or persisted uploads."""

import hashlib
import io
import json
import math
import secrets
import threading
import time
import webbrowser
import zipfile
from collections import OrderedDict
from pathlib import Path

from flask import Flask, Response, abort, render_template, request, session
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter

from . import __version__
from .experiment import paired, read_sheet, template
from .ingest import sequence

KINDS = {"potency": "Cell-based potency", "dar": "DAR retention"}
EXCEL = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def _summary(result):
    groups = result["groups"]
    b = Workbook()
    s = b.active
    s.title = "Summary"
    fields = [k for k in groups[0] if k != "pairs"]
    s.append(fields)
    p = b.create_sheet("Paired values")
    p.append(
        ["summary_row", "data_row", "experiment_id", "control_nM_or_DAR", "test_nM_or_DAR", "ratio"]
    )
    for i, g in enumerate(groups, 2):
        s.append([g[k] for k in fields])
        for row in g["pairs"]:
            p.append([i, *row.values()])
    m = b.create_sheet("Metadata")
    m.append(["field", "value"])
    for key, value in result.items():
        if key != "groups":
            m.append([key, value])
    for sheet in (s, p, m):
        sheet.freeze_panes = "B2"
        sheet.auto_filter.ref = sheet.dimensions
        for j, col in enumerate(sheet[1], 1):
            sheet.column_dimensions[get_column_letter(j)].width = 22
            col.font = Font(bold=True, color="FFFFFF")
            col.fill = PatternFill("solid", fgColor="16545B")
    m.column_dimensions["B"].width = 78
    f = io.BytesIO()
    b.save(f)
    return f.getvalue()


def analyze_book(blob, kind):
    groups = paired(read_sheet(blob, kind), kind)
    demo = [g["study"].upper() == "DEMO" for g in groups]
    if any(demo) and not all(demo):
        raise ValueError(
            "The study ID DEMO is reserved for examples. Remove the example rows and try again."
        )
    return dict(
        version=__version__,
        kind=kind,
        sha256=hashlib.sha256(blob).hexdigest(),
        demo=all(demo),
        value_unit="nM" if kind == "potency" else "DAR",
        ratio_unit="fold" if kind == "potency" else "fraction",
        estimator="geometric_mean_of_paired_ratios"
        if kind == "potency"
        else "arithmetic_mean_of_paired_ratios",
        interval="pointwise_95_percent_log_t_when_estimable"
        if kind == "potency"
        else "observed_min_max",
        groups=groups,
    )


def _plot(g, kind):
    """Use one symmetric log axis per cell contrast, or a linear scale starting at zero."""
    if kind == "potency":
        bound = max(1, math.ceil(max(abs(math.log2(g[k])) for k in ("minimum", "maximum"))))
        left, right = 2.0**-bound, 2.0**bound

        def position(v):
            return 50 + 49 * math.log2(v) / bound
    else:
        left, right = 0, max(1, g["maximum"])

        def position(v):
            return 1 + 98 * v / right

    return dict(
        left=left,
        right=right,
        baseline=position(1),
        estimate=position(g["ratio"]),
        points=[(p["experiment"], position(p["ratio"])) for p in g["pairs"]],
    )


def _show_ratio(value, kind):
    """Increase precision if rounding would change the reading relative to baseline."""
    scale = 1 if kind == "potency" else 100
    number = value * scale
    for digits in (4, 6, 9, 12, 15, 17):
        label = format(number, f".{digits}g")
        if value == 1 or float(label) != scale:
            return label
    return repr(number)


def create_app():
    app = Flask(__name__, template_folder=str(Path(__file__).parent))
    app.config.update(
        SECRET_KEY=secrets.token_hex(32),
        MAX_CONTENT_LENGTH=4_000_000,
        SESSION_COOKIE_SAMESITE="Strict",
        TRUSTED_HOSTS=["localhost", "127.0.0.1"],
    )
    cache = OrderedDict()
    lock = threading.Lock()

    def expire():
        for key, (until, _) in list(cache.items()):
            if until <= time.monotonic():
                cache.pop(key)

    @app.before_request
    def check():
        if request.method == "POST" and (
            request.headers.get("Origin", request.host_url.rstrip("/"))
            != request.host_url.rstrip("/")
            or request.headers.get("Sec-Fetch-Site") == "cross-site"
        ):
            abort(403)

    @app.after_request
    def local(response):
        response.headers.update(
            {
                "Cache-Control": "no-store",
                "X-Content-Type-Options": "nosniff",
                "Content-Security-Policy": "default-src 'none'; script-src 'self'; style-src 'unsafe-inline'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'",
            }
        )
        return response

    @app.get("/")
    def home():
        return render_template("lab.html", kinds=KINDS, error=None)

    @app.route("/evidence", methods=["GET", "POST"])
    def evidence():
        questions = (
            ("identity", "Can you trace each sample to a clone, construct and conjugation lot?"),
            ("context", "Do the samples share a documented antigen context, assay and time point?"),
            ("controls", "Are the controls and independent experiment IDs documented?"),
            ("binding", "Does the binding record distinguish affinity from apparent cell binding?"),
            (
                "uptake",
                "Does the uptake assay distinguish surface signal from intracellular signal?",
            ),
            ("location", "Is lysosomal localization supported by a compartment marker?"),
            (
                "quality",
                "Are parent and conjugate measurements available for the same quality attribute?",
            ),
            ("safety", "Are relevant normal-cell and nonspecific binding data available?"),
        )
        review = request.method == "POST"
        statuses = {"yes": "Documented", "no": "Gap reported", "unknown": "Unknown"}
        records = [
            (key, question, statuses.get(request.form.get(key), "Unknown"))
            for key, question in questions
        ]
        return render_template("evidence.html", records=records, review=review)

    @app.post("/antibody")
    def antibody():
        chains = {}
        for field, label in (("vh", "VH"), ("vl", "VL"), ("antigen", "Antigen")):
            raw = request.form.get(field, "")
            if field == "antigen" and not raw.strip():
                continue
            try:
                if not raw.isascii():
                    raise ValueError
                chains[label] = sequence(raw)
            except ValueError:
                error = (
                    f"{label}: enter a single sequence using the 20 standard amino acid letters."
                )
                return render_template("lab.html", kinds=KINDS, error=error), 400
        return render_template(
            "lab.html",
            lengths={key: len(value) for key, value in chains.items()},
            identical=chains["VH"] == chains["VL"],
        )

    @app.get("/workbook.js")
    def workbook_script():
        return Response(
            Path(__file__).with_name("workbook.js").read_bytes(), mimetype="text/javascript"
        )

    @app.get("/template/<kind>")
    def example(kind):
        if kind not in KINDS:
            abort(404)
        demo = request.args.get("demo") == "1"
        name = kind + ("-example" if demo else "-blank") + ".xlsx"
        return Response(
            template(kind, demo),
            mimetype=EXCEL,
            headers={"Content-Disposition": f"attachment; filename={name}"},
        )

    @app.errorhandler(413)
    def large(error):
        return render_template(
            "lab.html", kinds=KINDS, error="Choose an Excel workbook no larger than 4 MB."
        ), 413

    @app.post("/review/<kind>")
    def review(kind):
        if kind not in KINDS:
            abort(404)
        demo = request.form.get("demo") == "1"
        try:
            if not demo and "file" not in request.files:
                raise ValueError("Choose an Excel workbook (.xlsx).")
            blob = template(kind, True) if demo else request.files["file"].read()
            result = analyze_book(blob, kind)
        except ValueError as exc:
            return render_template("lab.html", kinds=KINDS, error=str(exc)), 400
        except Exception:
            return render_template(
                "lab.html",
                kinds=KINDS,
                error="Unable to open this workbook. Paste only values into the blank .xlsx template.",
            ), 400
        token = secrets.token_hex(16)
        path = "/download/" + token
        context = dict(**result, title=KINDS[kind], plot=_plot, show=_show_ratio, near=math.isclose)
        f = io.BytesIO()
        with zipfile.ZipFile(f, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("report.html", render_template("measurement.html", **context, download=None))
            z.writestr(
                "result.json", json.dumps(result, ensure_ascii=False, allow_nan=False, indent=2)
            )
            z.writestr("summary.xlsx", _summary(result))
        owner = session.setdefault("id", secrets.token_hex(16))
        with lock:
            expire()
            while len(cache) >= 8:
                cache.popitem(last=False)
            cache[owner, token] = (time.monotonic() + 1800, f.getvalue())
        return Response(
            render_template("measurement.html", **context, download=path),
            headers={"X-Report": path},
        )

    @app.get("/download/<token>")
    def download(token):
        with lock:
            expire()
            value = cache.get((session.get("id"), token))
        if not value:
            abort(404)
        return Response(
            value[1],
            mimetype="application/zip",
            headers={"Content-Disposition": "attachment; filename=ADCLens-results.zip"},
        )

    return app


def serve_lab(port=0, open_browser=True):
    from waitress import create_server

    server = create_server(
        create_app(), host="127.0.0.1", port=port, threads=2, max_request_body_size=4_100_000
    )
    url = f"http://127.0.0.1:{server.effective_port}"
    print(f"ADCLens local workspace at {url}  |  Ctrl+C to stop", flush=True)
    if open_browser:
        webbrowser.open(url)
    server.run()
