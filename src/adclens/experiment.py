"""Paired experimental evidence. One input row per independent matched experiment."""

import io
import math
import statistics
import zipfile
from collections import defaultdict
from decimal import Decimal

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation
from scipy.stats import t

COMMON = ["study", "sample", "protocol", "matrix", "hours", "experiment_id"]
COLUMNS = {
    "potency": COMMON
    + [
        "endpoint",
        "control_id",
        "test_id",
        "control_value",
        "control_unit",
        "test_value",
        "test_unit",
    ],
    "dar": COMMON + ["control_value", "test_value"],
}
LABELS = dict(
    study="Study ID",
    sample="Sample ID",
    protocol="Protocol ID",
    matrix="Cell background",
    hours="Time (h)",
    experiment_id="Experiment ID",
    endpoint="Endpoint",
    control_id="Control ID",
    test_id="Test ID",
    control_value="Control concentration",
    control_unit="Control unit",
    test_value="Test concentration",
    test_unit="Test unit",
)
UNITS = {"pM": 0.001, "nM": 1.0, "uM": 1000.0, "µM": 1000.0, "μM": 1000.0, "mM": 1e6, "M": 1e9}
ENDPOINTS = ["IC50", "GI50", "EC50"]
NUMERIC = {"hours", "control_value", "test_value"}
MISSING = {
    "n/a",
    "na",
    "nan",
    "n.a.",
    "null",
    "none",
    "missing",
    "unknown",
    # Reject legacy Korean missing-value markers in pasted identifiers.
    "\ubbf8\uc0c1",  # unknown
    "\uacb0\uce21",  # missing
    "\uc5c6\uc74c",  # none
    "\ubbf8\uae30\uc7ac",  # unspecified
    ".",
}


def labels(kind):
    names = LABELS.copy()
    if kind == "dar":
        names.update(control_value="Initial DAR (0 h)", test_value="Measured DAR", matrix="Matrix")
    return [names[k] for k in COLUMNS[kind]]


def template(kind, demo=False):
    book = Workbook()
    sheet = book.active
    sheet.title = "Data"
    headers = labels(kind)
    sheet.append(headers)
    sheet.freeze_panes = "B2"
    sheet.sheet_view.showGridLines = True
    sheet.row_dimensions[1].height = 32
    for i, c in enumerate(sheet[1], 1):
        c.font = Font(name="Calibri", bold=True, color="FFFFFF")
        c.fill = PatternFill("solid", fgColor="105E63" if i <= 6 else "224266")
        c.alignment = Alignment(horizontal="center", vertical="center")
        sheet.column_dimensions[get_column_letter(i)].width = max(22, len(c.value) + 5)
        if COLUMNS[kind][i - 1] not in NUMERIC:
            sheet.column_dimensions[get_column_letter(i)].number_format = "@"
    if kind == "potency":
        for col, values in [("G", ENDPOINTS), ("K", list(UNITS)), ("M", list(UNITS))]:
            dv = DataValidation(
                type="list", formula1='"' + ",".join(values) + '"', showErrorMessage=True
            )
            sheet.add_data_validation(dv)
            dv.add(f"{col}2:{col}5001")
    if demo:
        for i in range(3):
            row = [
                "DEMO",
                "Sample-A",
                "Protocol-1",
                "Cell-A" if kind == "potency" else "Serum-A",
                72 if kind == "potency" else 96,
                f"Exp-{i + 1}",
            ]
            sheet.append(
                row
                + (
                    ["IC50", "Parent", "Test", 10, "nM", [20, 0.04, 10][i], ["nM", "µM", "nM"][i]]
                    if kind == "potency"
                    else [4, [3, 3.2, 4][i]]
                )
            )
    info = book.create_sheet("Instructions")
    info.column_dimensions["A"].width = 118
    for s in [
        "ADCLens 0.2.0  |  Data entry template  |  For research use only",
        "This example contains synthetic data. Use the blank template for your own measurements."
        if demo
        else "Enter values on the Data sheet starting in row 2. Keep the column names and order unchanged.",
        "Enter one matched pair per independent experiment. Give each experiment a unique ID within its group.",
        "Summarize replicate wells using a prespecified method before entering the results.",
        "ADCLens groups rows by study, sample, protocol, cell background or matrix, and time.",
        "Use distinct sample IDs for different drug forms and distinct protocol IDs for different assay conditions.",
        "Enter IDs as text. DEMO is reserved for examples. Do not use missing-value markers such as NA, N/A or NULL.",
        "Enter time in hours and measurements as numbers. Do not use dates, percentages, inequalities or formulas.",
        "This template cannot represent missing measurements or values below the limit of detection.",
        *(
            [
                "Enter the initial DAR (0 h) and the DAR measured later in the same experiment.",
                "For example, if the initial DAR is 4 and retention is 75%, enter 3 as the measured DAR.",
            ]
            if kind == "dar"
            else [
                "Fit concentration–response curves separately. Enter positive endpoint concentrations and their units.",
                "ADCLens converts concentrations to nM and groups results by endpoint, control ID and test ID.",
                "Choose IC50, GI50 or EC50. Use different IDs for the control and test groups.",
            ]
        ),
    ]:
        info.append([s])
    f = io.BytesIO()
    book.save(f)
    return f.getvalue()


def read_sheet(blob, kind):
    with zipfile.ZipFile(io.BytesIO(blob)) as archive:
        if (
            sum(e.file_size for e in archive.infolist()) > 16_000_000
            or len(archive.infolist()) > 100
        ):
            raise ValueError(
                "Use a workbook with at most 100 files and 16 MB of uncompressed data."
            )
    book = load_workbook(io.BytesIO(blob), read_only=True, data_only=False, keep_links=False)
    try:
        if "Data" not in book.sheetnames:
            raise ValueError("The Data sheet is missing. Download a blank template and try again.")
        sheet = book["Data"]
        if (sheet.max_row or 0) > 5001 or (sheet.max_column or 0) > len(COLUMNS[kind]):
            raise ValueError("Keep the template columns unchanged and use at most 5,000 data rows.")
        # Some spreadsheet exporters understate the worksheet's used range.
        sheet.reset_dimensions()
        it = sheet.iter_rows()
        if [c.value for c in next(it, [])] != labels(kind):
            raise ValueError(
                "Check the column names and order against the template for this assay."
            )
        records = []
        for i, row in enumerate(it, 2):
            if i > 5001:
                raise ValueError("Use at most 5,000 data rows.")
            if all(c.value is None for c in row):
                continue
            if len(row) != len(COLUMNS[kind]):
                raise ValueError(
                    f"Row {i} has the wrong number of columns. Check for missing values."
                )
            if any(c.data_type in ("f", "e", "b") for c in row):
                raise ValueError(
                    f"Row {i} contains a formula, an error or a Boolean value. Paste only values."
                )
            for key, cell in zip(COLUMNS[kind], row, strict=True):
                fmt = cell.number_format or "General"
                if cell.data_type == "d" or any(sym in fmt for sym in "%％<>≤≥"):
                    raise ValueError(
                        f"Row {i} uses a date, percentage or inequality format. "
                        "Enter absolute measurements and time in hours as plain numbers."
                    )
                if key not in NUMERIC and cell.data_type == "n" and fmt not in ("General", "@"):
                    raise ValueError(
                        f"Row {i} uses a number format for an identifier. Enter IDs as text."
                    )
            records.append(
                dict(zip(COLUMNS[kind], [c.value for c in row], strict=True), source_row=i)
            )
        if not records:
            raise ValueError("The Data sheet contains no measurements.")
        return records
    finally:
        book.close()


def _number(value, allow_zero=False):
    n = float(value)
    if not math.isfinite(n) or n < 0 or (n == 0 and not allow_zero):
        raise ValueError("invalid magnitude")
    return n


def paired(data, kind):
    buckets = defaultdict(dict)
    for i, r in enumerate(data, 2):
        line = r.get("source_row", i)

        def text(key, row=r):
            v = str(row[key]).strip() if row[key] is not None else ""
            if (
                not v
                or v.casefold() in MISSING
                or len(v) > 100
                or v[0] in "=+@-"
                or any(ord(c) < 32 for c in v)
            ):
                raise ValueError("invalid ID")
            return v

        try:
            group = (
                text("study"),
                text("sample"),
                text("protocol"),
                text("matrix"),
                _number(r["hours"]),
            )
            run = text("experiment_id")
            c = _number(r["control_value"])
            v = _number(r["test_value"], kind == "dar")
            if kind == "potency":
                group += (text("endpoint"), text("control_id"), text("test_id"))
                if group[5] not in ENDPOINTS or group[6] == group[7]:
                    raise ValueError("endpoint or arm")
                # Preserve equality of decimal inputs such as 0.009 nM and 9 pM.
                c = float(Decimal(str(c)) * Decimal(str(UNITS[text("control_unit")])))
                v = float(Decimal(str(v)) * Decimal(str(UNITS[text("test_unit")])))
            if not 1e-50 <= c <= 1e50 or not (v == 0 and kind == "dar" or 1e-50 <= v <= 1e50):
                raise ValueError("invalid concentration")
        except (TypeError, ValueError, KeyError, OverflowError) as exc:
            raise ValueError(
                f"Row {line} is invalid. Check IDs, time, measurements, endpoints and units. "
                "Do not use inequalities or leave values blank."
            ) from exc
        if run in buckets[group]:
            raise ValueError(
                f"Row {line} repeats an experiment ID within this group. "
                "Summarize technical replicates before entering the results."
            )
        buckets[group][run] = dict(row=line, experiment=run, control=c, test=v, ratio=v / c)
    result = []
    for group, items in buckets.items():
        values = [x["ratio"] for x in items.values()]
        n = len(values)
        low = high = None
        direction = "descriptive"
        if kind == "potency":
            logs = list(map(math.log2, values))
            center = statistics.mean(logs)
            ratio = 2**center
            # Unit conversion can introduce tiny differences between equal ratios.
            if n >= 3 and not math.isclose(min(values), max(values), rel_tol=1e-12):
                radius = float(t.ppf(0.975, n - 1)) * statistics.stdev(logs) / math.sqrt(n)
                if center - radius < -1022 or center + radius >= 1024:
                    raise ValueError(
                        "The confidence interval exceeds the numerical range for the group "
                        f"starting in row {next(iter(items.values()))['row']}. Check values and units."
                    )
                low, high = 2 ** (center - radius), 2 ** (center + radius)
                direction = "higher" if low > 1 else "lower" if high < 1 else "uncertain"
        else:
            ratio = statistics.mean(values)
        result.append(
            dict(
                study=group[0],
                sample=group[1],
                protocol=group[2],
                matrix=group[3],
                hours=group[4],
                endpoint=group[5] if kind == "potency" else "DAR",
                control_id=group[6] if kind == "potency" else "0 h",
                test_id=group[7] if kind == "potency" else f"{group[4]:g} h",
                n=n,
                ratio=ratio,
                low=low,
                high=high,
                minimum=min(values),
                maximum=max(values),
                direction=direction,
                pairs=list(items.values()),
            )
        )
    return result
