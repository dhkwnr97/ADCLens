"""Audit the provenance and comparability of published ADC measurements."""

import csv
import hashlib
import re
import xml.etree.ElementTree as ET
from decimal import Decimal
from pathlib import Path

ROOT = Path("data/external/validation")
OUT = Path("reports/validation")
PINS = {
    "PMC6938348": "afd3d14620ef7b61d7d579a5fb6cb9678cf34c138566aed92b01356ed9d85d33",
    "PMC6482108": "85ff3266db09b59fbd8b81a1514ad4d8cd0d3fcb738b13044dfc2445b7f1b3ad",
    "PMC7143411": "9da8e0148f7410b5223379ddc39260500ab6dfb06831424dd5a55af27e1355d6",
    "PMC12409547": "8d6bef93d046f1997c1cb3a4b7e64d87cc06a4e5643854389bd1e2e5d77d0aa8",
}


def source(pmc):
    raw = (ROOT / f"{pmc}.1.xml").read_bytes()
    if hashlib.sha256(raw).hexdigest() != PINS[pmc]:
        raise ValueError(f"Unexpected source version for {pmc}")
    return ET.fromstring(raw)


def text(element):
    return " ".join("".join(element.itertext()).split())


def linkage():
    """Return curated evidence categories anchored to specific source panels."""
    panel = source("PMC6938348")
    series = source("PMC6482108")
    checks = [
        (panel, "table-wrap", 3, "binding kinetics"),
        (panel, "fig", 5, "pHAb-labelled"),
        (panel, "table-wrap", 7, "directly conjugated"),
        (series, "fig", 1, "Binding assay"),
        (series, "fig", 1, "Internalization rate"),
        (series, "fig", 2, "Lamp1"),
    ]
    for article, tag, number, phrase in checks:
        if phrase not in text(article.findall(".//" + tag)[number - 1]):
            raise ValueError("Evidence anchor missing")
    return [
        dict(
            source="PMC6938348",
            scope="HER2 antibody variants",
            binding="Kinetics (Table 3)",
            uptake="Acidic compartments (Fig. 5)",
            lysosomal_evidence="Unresolved",
            limitation="Labelled antibodies and direct conjugates differ (Table 7).",
        ),
        dict(
            source="PMC6482108",
            scope="One GPC3 antibody backbone, two conjugates",
            binding="Cell binding (Fig. 1D)",
            uptake="Internalization (Fig. 1E)",
            lysosomal_evidence="LAMP1 imaging (Fig. 2)",
            limitation="No independent clone comparison or direct lysosomal flux measurement.",
        ),
    ]


def delta(pmc, location, metric, parent, conjugate, before, after):
    values = [Decimal(x.removesuffix("%")) for x in (before, after)]
    if not all(x.is_finite() and 0 <= x <= 100 for x in values):
        raise ValueError("Invalid SEC percentage")
    return dict(
        source=pmc,
        location=location,
        metric=metric,
        parent=parent,
        conjugate=conjugate,
        reference_percent=values[0],
        conjugate_percent=values[1],
        change_percentage_points=values[1] - values[0],
    )


def sec():
    caption = text(source("PMC7143411").findall(".//fig")[3])
    amounts = dict(re.findall(r"(trastuzumab-[A-Za-z-]+) \(([0-9.]+)% monomer\)", caption))
    result = []
    for platform in ("CHO", "Conamax"):
        parent = f"trastuzumab-{platform}"
        result.append(
            delta(
                "PMC7143411",
                "Figure 4",
                "SEC monomer",
                parent,
                parent + "-MMAE",
                amounts[parent],
                amounts[parent + "-MMAE"],
            )
        )
    rows = [
        [text(cell) for cell in row] for row in source("PMC12409547").findall(".//table-wrap//tr")
    ]
    header, control, *arms = rows
    if header[-1] != "Aggregation in SEC" or control[0] != "Trastuzumab" or len(arms) != 2:
        raise ValueError("Unexpected SEC table")
    for arm in arms:
        result.append(
            delta(
                "PMC12409547",
                "Table 1",
                "SEC aggregation",
                control[0],
                arm[0],
                control[-1],
                arm[-1],
            )
        )
    return result


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for name, rows in [("endpoint_coverage", linkage()), ("sec_comparisons", sec())]:
        with (OUT / f"{name}.csv").open("w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=rows[0])
            writer.writeheader()
            writer.writerows(rows)
        print(name, len(rows))


if __name__ == "__main__":
    main()
