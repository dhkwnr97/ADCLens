"""Table 3 transcriber for the pinned Roth et al. confirmation experiment."""

import re
from collections import Counter
from pathlib import Path

from pypdf import PdfReader

from .io import digest, save, table
from .report import render

PIN = "3e9be63bec47798a3f78bd4f75821a801d89fd177b9c18e9d9361ef39462eafa"
SCALES = {"pM": 0.001, "nM": 1.0, "μM": 1000.0}
NUMBER = r"([0-9]+(?:\.[0-9]+)?)"
PAIR = NUMBER + r" ± " + NUMBER
FORMAT = re.compile(r"(.+?) \((nM|pM|μM)\) " + PAIR + (" " + PAIR + " " + NUMBER) * 3)


def parse_row(text: str, index: int):
    m = FORMAT.fullmatch(" ".join(text.replace("µ", "μ").split()))
    if not m:
        raise ValueError(f"unrecognized Table 3 row {index}")
    drug, unit, *fields = m.groups()
    control, sd, *arms = map(float, fields)
    factor = SCALES[unit]
    if control <= 0:
        raise ValueError("invalid control GI50")
    rows = []
    for j, (target, line) in enumerate([("ABCB1", "MDR19"), ("ABCG2", "R5"), ("ABCC1", "MRP1")]):
        value, error, rr = arms[3 * j : 3 * j + 3]
        rows.append(
            dict(
                study="R079",
                locator=f"Table 3 p9 row {index}",
                compound=drug,
                species="free_drug",
                endpoint="GI50",
                hours=72,
                experiments=3,
                transporter=target,
                cell=line,
                control_cell="pcDNA",
                unit=unit,
                control=control,
                control_sd=sd,
                mean=value,
                sd=error,
                control_nM=control * factor,
                mean_nM=value * factor,
                reported_rr=rr,
                ratio_of_printed_means=value / control,
            )
        )
    return rows


def confirmation(pdf: Path, out: Path):
    if digest(pdf) != PIN:
        raise ValueError("R079 confirmation PDF SHA-256 mismatch")
    page = PdfReader(pdf).pages[8].extract_text().replace("µ", "μ")
    block = page.partition("Drug pcDNA MDR19 RR R5 RR MRP1 RR")[2].partition("Results are mean GI")[
        0
    ]
    lines = [s for s in block.splitlines() if s.strip()]
    rows = [r for i, line in enumerate(lines, 1) for r in parse_row(line, i)]
    if len({r["compound"] for r in rows}) != 13 or len(rows) != 39:
        raise ValueError("incomplete Table 3")
    table(out / "confirmation.parquet", rows)
    table(out / "evidence.tsv", rows)
    summary = dict(
        compounds=13, contrasts=39, unit_counts=dict(Counter(r["unit"] for r in rows[::3]))
    )
    save(out / "qc.json", summary)
    render(
        out,
        "Transporter confirmation evidence",
        "Roth et al. · Cancer Drug Resistance · Table 3 · DOI 10.20517/cdr.2025.151. Three-day GI50 measurements in transfected HEK cells compared with the empty-vector control.",
        {"Free compounds": 13, "Transporters": 3, "Contrasts": 39, "Experiments per mean": 3},
        "The 39 contrasts share controls. Rounding of printed means can change a recomputed relative resistance (RR). The published RR is preserved separately. These are selected compounds.",
        [
            (
                "GI50 in nM and dimensionless resistance ratios",
                [
                    {
                        "Drug": r["compound"],
                        "Transporter": r["transporter"],
                        "Control": r["control_nM"],
                        "Expressing": r["mean_nM"],
                        "Reported RR": r["reported_rr"],
                        "From means": round(r["ratio_of_printed_means"], 3),
                    }
                    for r in rows
                ],
            )
        ],
        {"summary": summary, "records": rows},
    )
    return summary
