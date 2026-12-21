"""Validate local query files and render reports without exposing raw sequences."""

import csv
import re
from pathlib import Path

from Bio import SeqIO
from jinja2 import Environment, PackageLoader, StrictUndefined

from . import __version__
from .ingest import parse_dar, read_adc, sequence
from .io import save, table
from .payloadshift import describe

REQUIRED = {"ab_id", "antigen_id", "linker_smiles", "payload_smiles", "dar_raw"}


def inputs(path: Path, fasta: Path | None = None):
    mapping = {}
    if fasta:
        with fasta.open(encoding="utf-8-sig") as f:
            for rec in SeqIO.parse(f, "fasta"):
                if rec.id in mapping or not rec.id.endswith(("|VH", "|VL")):
                    raise ValueError("expected unique ab_id|VH and ab_id|VL FASTA records")
                mapping[rec.id] = sequence(str(rec.seq))
    pairs = {}
    ids = set()
    data = []
    with path.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f, delimiter="\t")
        fields = reader.fieldnames or []
        if (
            not REQUIRED <= set(fields)
            or len(set(fields)) != len(fields)
            or set(fields) - REQUIRED - {"record_id", "vh", "vl"}
        ):
            raise ValueError("invalid or ambiguous TSV header")
        if ("vh" in fields) != ("vl" in fields) or fasta and "vh" in fields:
            raise ValueError("choose paired TSV chains or FASTA")
        for r in reader:
            line = reader.line_num
            try:
                if None in r or not all(r.values()):
                    raise ValueError("missing or extra field")
                key = r["ab_id"]
                rid = r.get("record_id", f"row-{line}")
                if rid in ids or any(
                    not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,79}", v)
                    for v in (key, rid, r["antigen_id"])
                ):
                    raise ValueError("invalid identifier or repeated record_id")
                ids.add(rid)
                if fasta:
                    r["vh"], r["vl"] = mapping[key + "|VH"], mapping[key + "|VL"]
                if "vh" in r:
                    pair = sequence(r["vh"]), sequence(r["vl"])
                    r["vh"], r["vl"] = pair
                    if pairs.setdefault(key, pair) != pair:
                        raise ValueError("conflicting chain pair")
                lo, hi = parse_dar(r["dar_raw"])
                for k in ("linker", "payload"):
                    describe(r[k + "_smiles"], k)
                data.append(
                    {**r, "record_id": rid, "source_row": line, "dar_low": lo, "dar_high": hi}
                )
            except (ValueError, KeyError, RuntimeError) as exc:
                raise ValueError(f"row {line}: {exc}") from exc
    if not data:
        raise ValueError("empty input")
    return data


def render(out, title, intro, stats, note, sections, result):
    env = Environment(
        loader=PackageLoader("adclens", ""), autoescape=True, undefined=StrictUndefined
    )
    html = env.get_template("report.html").render(
        title=title, intro=intro, stats=stats, note=note, sections=sections, version=__version__
    )
    save(out / "report.json", result)
    (out / "report.html").write_text(html, encoding="utf-8")
    md = [f"# {title}", intro, note]
    for name, rows in sections:
        if rows:
            lines = ["| " + " | ".join(rows[0]) + " |", "|" + "---|" * len(rows[0])]
            lines.extend(
                "| " + " | ".join(str(v) if v is not None else "—" for v in r.values()) + " |"
                for r in rows
            )
            md.extend(["## " + name, "\n".join(lines)])
    (out / "report.md").write_text("\n\n".join(md) + "\n", encoding="utf-8")
    return result


def _support(reference):
    pairs, chem = {}, {}
    for r in read_adc(reference):
        try:
            pair = tuple(sequence(s) for s in r.ab)
            pairs.setdefault(pair, set()).add(r.source_row)
        except ValueError:
            pass
        try:
            key = tuple(describe(getattr(r, k), k)["canonical"] for k in ("payload", "linker"))
            chem.setdefault(key, set()).add(r.source_row)
        except ValueError:
            pass
    return pairs, chem


def analyze(path: Path, out: Path, fasta=None, reference=None):
    queries = inputs(path, fasta)
    pairs, chem = _support(reference) if reference else ({}, {})
    records, chemicals, evidence = [], [], []
    for q in queries:
        rid = q["record_id"]
        mols = [describe(q[k + "_smiles"], k) for k in ("payload", "linker")]
        chemicals.extend(dict(record_id=rid, **m) for m in mols)
        has_pair = "vh" in q
        ab = pairs.get((q.get("vh"), q.get("vl")), set())
        ch = chem.get(tuple(m["canonical"] for m in mols), set())
        reasons = ["NO_CONTEXT", "NO_STRUCTURE", "MODEL_NOT_VALIDATED"]
        if not has_pair:
            reasons.append("NO_SEQUENCE")
        if not reference:
            reasons.append("NO_REFERENCE")
        elif has_pair and not ab & ch:
            reasons.append("NO_JOINT_MATCH")
        if any(m["unassigned"] for m in mols):
            reasons.append("UNASSIGNED_STEREO")
        records.append(
            dict(
                record_id=rid,
                source_row=q["source_row"],
                dar_low=q["dar_low"],
                dar_high=q["dar_high"],
                antibody_n=len(ab) if reference and has_pair else None,
                chemistry_n=len(ch) if reference else None,
                joint_n=len(ab & ch) if reference and has_pair else None,
                matched_ab_rows=sorted(ab),
                matched_chem_rows=sorted(ch),
                prediction=None,
                abstain=True,
                reasons=reasons,
            )
        )
        evidence.append(
            {
                "Record": rid,
                "TSV row": q["source_row"],
                "DAR": q["dar_raw"],
                "Antibody": records[-1]["antibody_n"],
                "Chemistry": records[-1]["chemistry_n"],
                "Both": records[-1]["joint_n"],
                "Decision": "Hold",
            }
        )
    table(out / "records.parquet", records)
    table(out / "chemical_evidence.parquet", chemicals)
    table(out / "evidence.tsv", evidence)
    qc = dict(
        valid=len(records),
        unique_chemistry=len({(r["linker_smiles"], r["payload_smiles"]) for r in queries}),
        abstained=len(records),
    )
    save(out / "qc.json", qc)
    sections = [
        ("Reference row counts", evidence),
        (
            "Calculated parent properties",
            [
                {
                    "Record": m["record_id"],
                    "Role": m["role"],
                    "MW (Da)": round(m["mw"], 2),
                    "TPSA (Å²)": round(m["tpsa"], 2),
                    "cLogP": round(m["clogp"], 2),
                    "Charge": m["charge"],
                    "Stereo unknown": m["unassigned"],
                }
                for m in chemicals
            ],
        ),
        (
            "Why the answer is held",
            [{"Record": r["record_id"], "Reasons": ", ".join(r["reasons"])} for r in records],
        ),
    ]
    return render(
        out,
        "Conjugate evidence review",
        "Reference overlap uses normalized chain pairs and canonical isomeric component strings. A dash means unavailable. A zero means the reference was searched.",
        {
            "Input rows": len(records),
            "Chemical pairs": qc["unique_chemistry"],
            "Predictions withheld": len(records),
        },
        "No matched assay context or validated efficacy model. Sequence and chemistry matches alone cannot establish activity.",
        sections,
        dict(scope="research_only", records=records, qc=qc),
    )
