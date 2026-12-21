"""Study-specific evidence. Preserve every raw endpoint and isolate incompatible contrasts."""

import csv
import json
import math
from pathlib import Path

from openpyxl import load_workbook

from .io import digest, save, table
from .payloadshift import describe

# Parent, resistant and inhibitor arms in the depositor's project index.
PANELS = [
    ("R098", "ABCB1_KB", 72, [1346986, 1346987]),
    ("R079", "ABCB1_KB", 48, [2061305, 2061304, 2202239]),
    ("R079", "ABCB1_HEK", 48, [2061306, 2061318, 2061317]),
    ("R079", "ABCG2_H460", 48, [2061321, 2061320, 2061319]),
    ("R079", "ABCG2_HEK", 48, [2061324, 2061323, 2061322]),
]
PINS = json.loads(Path(__file__).with_name("screens.json").read_text(encoding="utf-8"))


def ratio(a, b):
    """Only return an uncensored, directly comparable resistant/parent ratio."""
    if a["arm"] != "parent" or b["arm"] != "resistant":
        return None
    if any(
        not a[k] or a[k] != b[k]
        for k in ("sid", "cid", "study", "hours", "system", "unit", "endpoint")
    ):
        return None
    if any(r["flag"] or not r["potency"] or not 0 < r["potency"] < math.inf for r in [a, b]):
        return None
    return b["potency"] / a["potency"]


def _file(root, aid):
    folder = root / f"AID{aid}"
    if not folder.resolve().is_relative_to(root.resolve()) or folder.is_symlink():
        raise ValueError("linked assay directory")
    paths = [
        p
        for p in folder.glob("*.csv")
        if not p.is_symlink() and p.resolve().is_relative_to(root.resolve())
    ]
    if len(paths) != 1 or digest(paths[0]) != PINS[str(aid)]:
        raise ValueError(f"AID {aid} missing, ambiguous or changed")
    return paths[0]


def _arm(root, study, system, hours, aid, arm):
    records = {}
    unit = None
    with _file(root, aid).open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        for r in reader:
            tag = r["PUBCHEM_RESULT_TAG"]
            if tag == "RESULT_UNIT":
                unit = r["Potency"] or None
            if not tag.isdigit():
                continue
            sid = r["PUBCHEM_SID"]
            if not sid.isdigit() or sid in records:
                raise ValueError(f"invalid or repeated SID in {aid}")
            raw = r["Potency"]
            url = r["PUBCHEM_ACTIVITY_URL"]
            flag = None
            if aid == 2202239 and tag == "15":
                flag = "INCOMPLETE_CURVE"
            if aid == 1346987 and "kbv1" in url.lower():
                flag = "URL_CELL_CONFLICT"
            records[sid] = dict(
                study=study,
                system=system,
                hours=hours,
                aid=aid,
                arm=arm,
                sid=sid,
                cid=r["PUBCHEM_CID"] or None,
                source_row=reader.line_num,
                tag=tag,
                endpoint="AC50" if unit == "MICROMOLAR" else "Potency",
                unit=unit,
                raw=raw,
                potency=float(raw) if raw else None,
                flag=flag,
                outcome=r["PUBCHEM_ACTIVITY_OUTCOME"],
                log_ac50=r["Fit_LogAC50"] or None,
                curve=r["Curve_Description"],
                curve_class=r["Fit_CurveClass"],
                url=url,
                excluded=r.get("Excluded_Points"),
                smiles=r["PUBCHEM_EXT_DATASOURCE_SMILES"],
            )
    return records


def read_screens(root: Path, out: Path):
    rows, matches, panel = [], [], []
    compounds = {}
    for study, system, hours, aids in PANELS:
        arms = []
        for aid, arm in zip(aids, ["parent", "resistant", "inhibitor"][: len(aids)], strict=True):
            data = _arm(root, study, system, hours, aid, arm)
            arms.append(data)
            rows.extend(data.values())
            if study == "R079":
                for sid, r in data.items():
                    key = sid, r["cid"], r["smiles"]
                    if key not in compounds:
                        compounds[key] = dict(
                            sid=sid, cid=r["cid"], **describe(r["smiles"], "free_drug")
                        )
        parent, resistant = arms[:2]
        if (
            parent.keys() != resistant.keys()
            or len(arms) > 2
            and not arms[2].keys() <= parent.keys()
        ):
            raise ValueError("SID sets do not match")
        for sid, p in parent.items():
            r = resistant[sid]
            value = ratio(p, r)
            matches.append(
                dict(
                    study=study,
                    system=system,
                    sid=sid,
                    cid=p["cid"],
                    parent_aid=aids[0],
                    resistant_aid=aids[1],
                    hours=hours,
                    parent_row=p["source_row"],
                    resistant_row=r["source_row"],
                    parent_value=p["potency"],
                    resistant_value=r["potency"],
                    ratio=value,
                    reason=p["flag"]
                    or r["flag"]
                    or (
                        "MISSING_CID"
                        if not p["cid"]
                        else "CID_MISMATCH"
                        if p["cid"] != r["cid"]
                        else "MISSING_POTENCY"
                        if None in (p["potency"], r["potency"])
                        else "UNIT_OR_ENDPOINT_UNVERIFIED"
                        if value is None
                        else None
                    ),
                )
            )
    with _file(root, 2202241).open(encoding="utf-8-sig", newline="") as f:
        for i, r in enumerate(csv.reader(f), 1):
            if i == 1:
                headers = r
            elif r[0].isdigit():
                for j, x in enumerate(r[8:], 8):
                    panel.append(
                        dict(
                            study="R079",
                            aid=2202241,
                            sid=r[1],
                            cid=r[2],
                            source_row=i,
                            column=j + 1,
                            cell=headers[j],
                            auc=float(x) if x else None,
                            ambiguous=headers[j] in ("", "#N/A"),
                        )
                    )
    table(out / "observations.parquet", rows)
    table(out / "matched_assays.parquet", matches)
    table(out / "cell_panel.parquet", panel)
    table(out / "chemical_evidence.parquet", list(compounds.values()))
    summary = dict(
        rows=len(rows),
        potencies=sum(r["potency"] is not None for r in rows),
        paired=len(matches),
        comparable=sum(r["ratio"] is not None for r in matches),
        panel_values=len(panel),
        ambiguous_panel_values=sum(r["ambiguous"] for r in panel),
        free_drug_records=len(compounds),
        by_aid={aid: sum(r["aid"] == int(aid) for r in rows) for aid in PINS if aid != "2202241"},
    )
    save(out / "assays.json", summary)
    return summary


def _source(root, pattern, pin):
    subdir, filename = pattern.split("/")
    if subdir == ".." or filename == "..":
        raise ValueError("invalid source pattern")
    files = [
        p
        for folder in root.glob(subdir)
        if not folder.is_symlink() and folder.resolve().is_relative_to(root.resolve())
        for p in folder.glob(filename)
        if not p.is_symlink() and p.resolve().is_relative_to(root.resolve())
    ]
    if len(files) != 1 or digest(files[0]) != pin:
        raise ValueError(f"source absent or changed: {pattern}")
    return files[0]


def studies(root: Path, out: Path):
    _source(
        root,
        "Linker*/bc4c00348.pdf",
        "483a47e94353434d0753567fb76624e8d55fa2ea51b14ada2c6909fa160c1f9d",
    )
    _source(
        root,
        "Linker*/bc4c00348_si_001.pdf",
        "de9b980504868af1bf413dabf6931b4e799e9d3ad0928f4015d9120afa0c7e3f",
    )
    grid = [
        dict(
            study="R062",
            source="10.1021/acs.bioconjchem.4c00348 Fig 5a",
            site=site,
            numbering="EU",
            linker=linker,
            payload="MMAE",
            matrix="culture medium",
            hours=96,
            retention_pct=None,
            evidence="GRAPH_ONLY",
        )
        for site in ("HC-A118C", "HC-A140C", "HC-E258C", "HC-S400C", "LC-K149C", "LC-V205C")
        for linker in ("L1a", "L1b", "L2", "L3", "L4")
    ]
    table(out / "site_design.tsv", grid)
    file = _source(
        root,
        "Generation*/41467_2024_53730_MOESM4_ESM.xlsx",
        "b68dbc3fcc0eef751859e6abf2d69fafc9fb2cdcd73113215e2b15d66b29d169",
    )
    b = load_workbook(file, data_only=True, read_only=True)
    result = []
    try:
        for figure in ("4b", "4c", "4d", "4e", "5a", "5b", "5c"):
            sheet = b["Figure " + figure]
            cells = list(sheet.values)
            ph = figure.startswith("4")
            for start in [4] if ph else [5, 12, 19] if figure == "5a" else [5, 11, 17]:
                group = "" if ph else str(cells[start - 3][1] or "N+C-format (Fig 5c)")
                for i in range(start, start + (1 if ph else 3 if figure == "5a" else 2)):
                    for j in range(2, 4 if figure == "5a" else 5):
                        result.append(
                            dict(
                                study="R171",
                                source="10.1038/s41467-024-53730-3 MOESM4",
                                locator=f"{sheet.title}!{chr(65 + j)}{i}",
                                group=group,
                                column=str(cells[start - 2][j]),
                                row=str(cells[i - 1][1]),
                                value=float(cells[i - 1][j]),
                                endpoint="relative_pHAb"
                                if figure == "4e"
                                else "absolute_pHAb"
                                if ph
                                else "within_group_activity",
                                concentration_nM={"4b": 500, "4c": 5, "4d": 0.5, "4e": 5}.get(
                                    figure
                                ),
                            )
                        )
    finally:
        b.close()
    table(out / "format_observations.parquet", result)
    return dict(site_design=len(grid), exact_retention=0, format_observations=len(result))
