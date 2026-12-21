"""Check published HEK-293 summary contrasts independently of any ADC prediction."""

import hashlib
import io
import json
import xml.etree.ElementTree as ET
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

from openpyxl import load_workbook

from adclens.experiment import template
from adclens.lab import analyze_book

SOURCE = Path("data/external/validation/PMC2394461.1.xml")
SHA = "db334242013002dab8edb78cca7d2a8217d81af33a0c225b7dafdeead698bf2e"


def audit(source=SOURCE):
    raw = source.read_bytes()
    if hashlib.sha256(raw).hexdigest() != SHA:
        raise ValueError("unreviewed cell study")
    root = ET.fromstring(raw)
    t = root.findall(".//table-wrap")[1]
    headings, units, *rows = [["".join(c.itertext()).strip() for c in row] for row in t.iter("tr")]
    if (
        headings[1:] != ["pcDNA3", "482G-1", "482R-2", "482T-10"]
        or units[1] != units[4]
        or units[4] != "IC50 (nM)"
        or units[5] != "RR"
        or len(rows) != 12
    ):
        raise ValueError("review Table 2 alignment")
    book = load_workbook(io.BytesIO(template("potency")))
    expected = {}
    for name, control, _, _, test, rr, _, _ in rows:
        a, b = [Decimal(v.split("±")[0]) for v in (control, test)]
        expected[name] = (b / a, Decimal(rr))
        book.active.append(
            [
                "PMC2394461",
                name,
                "Table 2 summary",
                "HEK-293",
                96,
                "Summary only",
                "IC50",
                "pcDNA3",
                "482R-2",
                float(a),
                "nM",
                float(b),
                "nM",
            ]
        )
    f = io.BytesIO()
    book.save(f)
    result = analyze_book(f.getvalue(), "potency")
    comparisons = []
    for group in result["groups"]:
        ratio, reported = expected[group["sample"]]
        if abs(float(ratio) - group["ratio"]) > 1e-11 or group["low"] is not None:
            raise ValueError("unexpected summary analysis")
        comparisons.append(
            dict(
                sample=group["sample"],
                ratio=group["ratio"],
                published=float(reported),
                agrees_at_printed_precision=ratio.quantize(reported, rounding=ROUND_HALF_UP)
                == reported,
            )
        )
    return f.getvalue(), dict(
        source_sha256=SHA,
        study="10.1038/sj.bjc.6601370",
        scope="Aggregate IC50 contrast, not raw pairs or an external predictive test",
        rows=comparisons,
    )


if __name__ == "__main__":
    folder = Path("reports/validation")
    folder.mkdir(exist_ok=True, parents=True)
    data, comparison = audit()
    (folder / "cell_summary_only.xlsx").write_bytes(data)
    (folder / "cell_audit.json").write_text(json.dumps(comparison, indent=2))
