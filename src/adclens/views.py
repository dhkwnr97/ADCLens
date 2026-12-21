"""Present measured quantities with endpoint-specific context."""

import json

import duckdb

from .io import save, table
from .report import render


def development(out, m):
    pilot = json.loads((out / "pilot.json").read_text())

    def perf(k):
        return [
            {
                "Model": name,
                "Brier": round(s["brier"], 6),
                "Average precision": round(s["average_precision"], 5),
            }
            for name, s in m[k]["models"].items()
        ]

    rows = [
        {"Exclusion": key, **dict(zip(pilot["models"], v["brier"], strict=True))}
        for key, v in pilot["splits"].items()
    ]
    risk = [
        {"Target": c, "Rows": v["n"], **{k: round(x, 6) for k, x in v.items() if k != "n"}}
        for c, v in m["clustered"]["risk"].items()
    ]
    table(out / "evidence.tsv", rows)
    with duckdb.connect() as db:
        counts = db.execute(
            "SELECT split, count(*), count(distinct record_id), min(train_n), max(train_n) FROM read_parquet(?) GROUP BY split ORDER BY split",
            [str(out / "oof.parquet")],
        ).fetchall()
    if len(counts) != 2 or any(n != m["eligible"] or n != u for _, n, u, _, _ in counts):
        raise ValueError("incomplete OOF evidence")
    qc = {
        "oof_counts": counts,
        "duplicates": pilot["keys"],
        "input_sha256": json.loads((out / "splits.json").read_text())["config"]["source"],
    }
    save(out / "qc.json", qc)
    sections = [
        ("Grouped double exclusion", perf("clustered")),
        ("Exact double exclusion", perf("exact")),
        (
            "Evaluation coverage",
            [dict(Split=k, Rows=n, Minimum=lo, Maximum=hi) for k, n, _, lo, hi in counts],
        ),
        ("Selective Brier error · frozen fusion predictor", risk),
        ("Workbook controls · all rows", rows),
    ]
    return render(
        out,
        "Where does the model hold up?",
        "ADCNet 10 nM binary codes. Both antibody and chemistry groups are held out. Lower Brier error is better. Minimum and maximum refer to training rows per fold.",
        {
            "Workbook rows": m["rows"],
            "Eligible pairs": m["eligible"],
            "Excluded": m["excluded"],
            "Connected groups": len(m["connected_sizes"]),
        },
        "Development only. One connected group prevents independent uncertainty estimates. The workbook lacks matched assay conditions. These scores cannot support clinical predictions.",
        sections,
        {"pilot": pilot, "metrics": m},
    )


def structure(path, out, chains, assembly, predicted):
    from .fabsite import geometry, load_cif

    d = load_cif(path)
    rows = geometry(d, *chains)
    meta = dict(
        entry=d.get("_entry.id", [None])[0],
        assembly=assembly,
        chains=chains,
        model=1,
        predicted=predicted,
        method=d.get("_exptl.method", [None])[0],
        resolution_A=d.get(
            "_refine.ls_d_res_high", d.get("_em_3d_reconstruction.resolution", [None])
        )[0],
    )
    table(out / "residue_evidence.parquet", rows)
    table(out / "evidence.tsv", rows)
    summary = []
    for role in ("heavy", "light", "antigen"):
        part = [r for r in rows if r["role"] == role]
        summary.append(
            {
                "Role": role,
                "Chain": part[0]["auth_chain"],
                "Residues": len(part),
                "Observed": sum(r["observed"] for r in part),
                "Unknown at 4.5 Å": sum(r["contact_45"] is None for r in part),
                "Within 4.5 Å": sum(r["contact_45"] is True for r in part),
                "Within 5 Å": sum(r["contact_50"] is True for r in part),
            }
        )
    interface = [
        {
            "Role": r["role"],
            "AA": r["aa"],
            "Author": r["auth_seq"] + (r["insertion"] or ""),
            "Label": r["label_seq"],
            "Distance (Å)": round(r["distance"], 3),
            "ΔSASA (Å²)": round(r["delta_sasa"], 2),
        }
        for r in rows
        if r["contact_50"]
    ]
    save(out / "qc.json", meta)
    return render(
        out,
        "Fab interface evidence",
        "Minimum heavy-atom distances in the selected three-chain subcomplex. Solvent exposure is relative to each isolated chain.",
        {
            "Assembly": assembly,
            "Residues": len(rows),
            "Missing": sum(not r["observed"] for r in rows),
            "Within 5 Å": len(interface),
        },
        ("Predicted coordinates. " if predicted else "User-declared experimental coordinates. ")
        + "Missing atoms can obscure contacts. Distances alone do not measure binding affinity or conjugation occupancy.",
        [("Mapped chains", summary), ("Interface residues", interface)],
        {"structure": meta, "summary": summary, "interface": interface},
    )
