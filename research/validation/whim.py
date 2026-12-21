"""Check experimental units and arithmetic in the published WHIM8 source workbook."""

import hashlib
import io
import json
import zipfile
from collections import Counter
from pathlib import Path

from openpyxl import load_workbook

ARCHIVE = Path("data/external/validation/41467_2023_44533_MOESM4_ESM.zip")
SHA = "7af8ee773aceb5f024218232bd833558ce8186c9c29a4892b9343bbfc67cd5ae"


def audit(rows):
    units = {}
    visits = set()
    errors = []
    for r in rows:
        animal, group, day = r[0], r[2], r[11]
        if None in (animal, group, day) or units.setdefault(animal, group) != group:
            raise ValueError("Missing or conflicting identifiers")
        if (animal, day) in visits:
            raise ValueError("Duplicate animal and day")
        visits.add((animal, day))
        x, y, v = r[7:10]
        errors.append(abs(x * y * y / 2 - v))
    days = sorted({d for _, d in visits})
    missing = Counter(d for a in units for d in days if (a, d) not in visits)
    return dict(
        animals=len(units),
        animals_by_group=dict(Counter(units.values())),
        visits=len(visits),
        days=days,
        missing_by_day=dict(missing),
        animals_with_incomplete_followup=sum(
            any((a, d) not in visits for d in days) for a in units
        ),
        arithmetic_matches=sum(e < 1e-5 for e in errors),
        max_absolute_error=max(errors),
    )


def run():
    if hashlib.sha256(ARCHIVE.read_bytes()).hexdigest() != SHA:
        raise ValueError("Unexpected archive")
    with zipfile.ZipFile(ARCHIVE) as z:
        data = z.read("source data files/in vivo/fig 5b WHIM8.xlsx")
    book = load_workbook(io.BytesIO(data), read_only=True, data_only=True)
    rows = book["Study Data"].values
    head = next(rows)
    if [head[i] for i in (0, 2, 7, 8, 9, 11)] != ["ID", "Grp #", "Cal X", "Cal Y", "Vol", "Day"]:
        raise ValueError("Unrecognized study schema")
    result = audit(rows)
    result["matches_caption_n"] = result["animals_by_group"] == dict.fromkeys(range(1, 7), 6)
    return result


if __name__ == "__main__":
    out = Path("reports/validation/whim8.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(run(), indent=2, allow_nan=False))
