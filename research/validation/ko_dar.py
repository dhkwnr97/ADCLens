"""Local source-to-workbook audit for Ko et al. (2021), human serum DAR."""

import hashlib
import io
import json
import math
import re
import xml.etree.ElementTree as ET
from decimal import Decimal
from pathlib import Path

from openpyxl import load_workbook

from adclens.experiment import template
from adclens.lab import analyze_book

SOURCE = Path("data/external/validation/PMC8081041.1.xml")
URL = "https://pmc-oa-opendata.s3.amazonaws.com/PMC8081041.1/PMC8081041.1.xml"
DOI = "10.1080/19420862.2021.1914885"
PIN = "b441696ee7a8917595f435268893e342a5263dd43e1c2eacf96d1a5533b99a58"
OUTPUT = Path("reports/validation")


def extract(raw):
    if hashlib.sha256(raw).hexdigest() != PIN:
        raise ValueError("Unreviewed XML snapshot")
    root = ET.fromstring(raw)
    if DOI not in [x.text for x in root.findall(".//article-id")]:
        raise ValueError("Study mismatch")
    table = root.find(".//table-wrap[@id='t0003']")
    rows = [["".join(c.itertext()) for c in row] for row in table.findall(".//tr")]
    if (rows[0][-1], rows[1][-2], rows[2][-2]) != ("Relative DAR (%)", "Human serum", "Day 7"):
        raise ValueError("Unexpected Table 3 column")
    references = {r[0]: Decimal(r[-2]) for r in rows[3:] if r[0] in {"T-N-F", "T-C-F"}}
    if set(references) != {"T-N-F", "T-C-F"}:
        raise ValueError("Missing Table 3 row")
    paragraphs = [" ".join("".join(p.itertext()).split()) for p in root.findall(".//body//p")]
    (paragraph,) = [p for p in paragraphs if "After 7 days of incubation in human serum" in p]
    matches = re.findall(r"from (\d+\.\d) to (\d+\.\d)\.", paragraph)
    # The pinned paragraph names the lower-loading sample, the repeat and T-C-F in order.
    samples = ["T-N-F lower baseline", "T-N-F higher baseline", "T-C-F"]
    return [
        (sample, Decimal(start), Decimal(end), references.get(sample.split()[0]))
        for sample, (start, end) in zip(samples, matches, strict=True)
    ]


def compare(start, end, reference):
    half = Decimal("0.05")
    lower = 100 * (end - half) / (start + half)
    upper = 100 * (end + half) / (start - half)
    value = 100 * end / start
    return {
        "computed_percent": float(value),
        "table3_percent": float(reference),
        "difference_pp": float(value - reference),
        "matches_at_table_precision": value.quantize(Decimal("0.1")) == reference,
        "rounding_envelope_percent": [float(lower), float(upper)],
        "inside_envelope": lower <= reference <= upper,
    }


def audit(raw):
    pairs = extract(raw)
    book = load_workbook(io.BytesIO(template("dar")))
    for sample, start, end, _ in pairs:
        book["Data"].append(
            [
                "PMC8081041",
                sample,
                "37 C LC-MS",
                "Human serum",
                168,
                "Published summary",
                float(start),
                float(end),
            ]
        )
    stream = io.BytesIO()
    book.save(stream)
    blob = stream.getvalue()
    result = analyze_book(blob, "dar")
    groups = {g["sample"]: g for g in result["groups"]}
    checks = []
    for sample, start, end, reference in pairs:
        group = groups[sample]
        if group["n"] != 1 or not math.isclose(group["ratio"], float(end / start), rel_tol=1e-14):
            raise ValueError("Workbook ratio or grouping mismatch")
        checks.append(
            {
                "sample": sample,
                "baseline": float(start),
                "day7": float(end),
                "workspace_percent": 100 * group["ratio"],
                **compare(start, end, reference),
            }
        )
    return blob, {
        "doi": DOI,
        "url": URL,
        "source_sha256": PIN,
        "version": result["version"],
        "scope": "Descriptive published summaries only. No independent run counts.",
        "comparison": "Both T-N-F summaries share one ambiguous Table 3 reference.",
        "checks": checks,
    }


def main():
    blob, report = audit(SOURCE.read_bytes())
    OUTPUT.mkdir(parents=True, exist_ok=True)
    (OUTPUT / "ko_summary_only.xlsx").write_bytes(blob)
    (OUTPUT / "ko_audit.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
