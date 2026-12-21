"""Read-only source inventory and pinned ADCNet adapter."""

import csv
import hashlib
import math
import re
from collections import Counter
from dataclasses import asdict, dataclass
from io import BytesIO
from pathlib import Path

from openpyxl import load_workbook

from .io import digest, save, table

EXPECTED = "c7f1cdaf8ffd7cab528316ce5a3f95299b0036940f2ca5322155d02fa1721186"
SOURCE = "https://github.com/idrugLab/ADCNet/blob/main/data.xlsx"
AA = set("ACDEFGHIKLMNPQRSTVWY")


def sequence(raw: str) -> str:
    seq = "".join(raw.split()).upper()
    if not seq or set(seq) - AA:
        raise ValueError("NONSTANDARD_SEQUENCE")
    return seq


def parse_dar(raw: str) -> tuple[float, float]:
    match = re.fullmatch(r"([0-9]+(?:\.[0-9]+)?)(?:\s*[-–]\s*([0-9]+(?:\.[0-9]+)?))?", raw.strip())
    if not match:
        raise ValueError("INVALID_DAR")
    lo, hi = map(float, (match[1], match[2] or match[1]))
    if not lo <= hi < math.inf:
        raise ValueError("INVALID_DAR")
    return lo, hi


@dataclass(frozen=True)
class ADC:
    record_id: str
    vh: str
    vl: str
    antigen: str
    payload: str
    linker: str
    dar_raw: str
    label: int
    dar_numeric: float
    source_row: int

    @property
    def ab(self):
        return self.vh, self.vl

    @property
    def chem(self):
        return self.payload, self.linker

    def export(self):
        lo, hi = parse_dar(self.dar_raw)
        return {
            **asdict(self),
            "dar_low": lo,
            "dar_high": hi,
            "asset_id": EXPECTED,
            "endpoint": "adcnet_label_10nM",
        }


def read_adc(path: Path) -> list[ADC]:
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != EXPECTED:
        raise ValueError("ADCNet SHA-256 mismatch, only the pinned workbook is supported")
    book = load_workbook(BytesIO(data), read_only=True, data_only=True)
    try:
        header, *raw = book.active.values
    finally:
        book.close()
    if header[10] != "label（10nm）" or len(header) != 15:
        raise ValueError("ADCNet schema mismatch")
    rows = [ADC(r[1], *r[4:9], str(r[9]), r[10], float(r[14]), i) for i, r in enumerate(raw, 2)]
    if len({r.record_id for r in rows}) != 435 or Counter(r.label for r in rows) != {
        0: 164,
        1: 271,
    }:
        raise ValueError("ADCNet QC failed")
    return rows


def inventory(root: Path) -> list[dict]:
    root = root.resolve()
    if not root.is_dir():
        raise ValueError("raw directory missing")
    refs = {}
    manifest = root / "manifest.tsv"
    if manifest.is_file() and not manifest.is_symlink():
        with manifest.open(encoding="utf-8-sig", newline="") as f:
            for r in csv.DictReader(f, delimiter="\t"):
                name = r["relative_path"].replace("\\", "/")
                if name in refs:
                    raise ValueError("duplicate manifest entry")
                refs[name] = r
    files = {
        p.relative_to(root).as_posix(): p
        for p in root.rglob("*")
        if not p.is_symlink() and p.is_file() and p.resolve().is_relative_to(root)
    }
    result = []
    for name in sorted(files.keys() | refs.keys()):
        p = files.get(name)
        actual = digest(p) if p else None
        ref = refs.get(name, {})
        if not p:
            status = "missing"
        elif p.suffix.lower() in {".url", ".lnk"}:
            status = "shortcut"
        elif ref:
            status = (
                "verified"
                if actual == ref["sha256"].lower()
                and int(ref.get("bytes", p.stat().st_size)) == p.stat().st_size
                else "mismatch"
            )
        else:
            status = "unverified"
        result.append(
            dict(
                path=name,
                sha256=actual,
                bytes=p.stat().st_size if p else None,
                status=status,
                source_url=ref.get("source_url"),
                acquired=ref.get("acquisition_date"),
                expected=ref.get("sha256"),
                mode=ref.get("retrieval_mode"),
                license=ref.get("license_status", "unknown"),
            )
        )
    return result


def audit_files(root: Path, out: Path):
    if out.resolve().is_relative_to(root.resolve()):
        raise ValueError("output inside raw inputs")
    rows = inventory(root)
    table(out / "assets.parquet", rows)
    table(
        out / "permissions.parquet",
        [
            dict(
                path=r["path"],
                sha256=r["sha256"],
                view="local",
                train="unverified",
                redistribute="unverified",
                commercial="unverified",
            )
            for r in rows
        ],
    )
    counts = Counter(r["status"] for r in rows)
    failed = [r for r in rows if r["status"] in ("missing", "mismatch")]
    qc = {
        "files": len(rows) - counts["missing"],
        "bytes": sum(r["bytes"] or 0 for r in rows),
        "status": dict(counts),
        "unique_digests": len({r["sha256"] for r in rows if r["sha256"]}),
        "asset_manifest_sha256": digest(out / "assets.parquet"),
    }
    save(out / "qc.json", qc)
    if failed:
        table(out / "rejected.tsv", failed)
        raise ValueError("manifest failed, inspect rejected.tsv")
    return qc
