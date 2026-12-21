"""Orientation sensitivity of 7OJH using a fixed experimental density mask."""

import csv
import hashlib
import json
from pathlib import Path

import gemmi
import numpy as np
from rdkit import Chem
from redock import PINS, pose_error
from scipy.spatial import cKDTree
from scipy.spatial.distance import cdist

BASE = Path("reports/cadd")
DENSITY = Path("data/external/emdb/EMD-12951.map.gz")
SHA = "1cb7480117e64ff2acad1dc8196a15399e69eb241b3851e5b1ab7dd58ad690bc"


def digest(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def matched(a, b):
    ids = sorted(a.keys() & b.keys())
    return tuple(np.array([c[i] for i in ids]) for c in (a, b))


def exchange(a, b):
    if a.shape != b.shape or len(a) < 3:
        raise ValueError("unmatched chains")
    x = np.vstack((a, b))
    y = np.vstack((b, a))
    c = x.mean(0)
    u, _, vt = np.linalg.svd((x - c).T @ (y - c))
    r = u @ np.diag([1, 1, np.sign(np.linalg.det(u @ vt))]) @ vt
    if not np.allclose(r @ r, np.eye(3), atol=1e-7) or not np.isclose(np.trace(r), -1):
        raise ValueError("no twofold exchange")

    def apply(p):
        return (p - c) @ r + c

    return apply, float(np.sqrt(np.mean(np.sum((apply(x) - y) ** 2, axis=1))))


def density_score(points, values, coords, z, sigma=1.0):
    distances = cdist(points, coords, "sqeuclidean")
    if distances.min() > (4 * sigma) ** 2:
        raise ValueError("pose outside the density mask")
    proxy = np.exp(-distances / (2 * sigma**2)) @ z
    if not np.ptp(values) or not np.ptp(proxy):
        raise ValueError("unscorable density")
    return float(np.corrcoef(values, proxy)[0, 1])


def mask(atoms, protein):
    if digest(DENSITY) != SHA:
        raise ValueError("unexpected map")
    m = gemmi.read_ccp4_map(str(DENSITY))
    if (
        m.grid.shape != (384, 384, 384)
        or m.axis_positions() != [0, 1, 2]
        or any(m.header_i32(i) for i in range(5, 8))
        or any(m.header_float(i) for i in range(50, 53))
        or not np.allclose(m.grid.unit_cell.parameters, (253.44, 253.44, 253.44, 90, 90, 90))
    ):
        raise ValueError("unexpected map frame")
    step = m.grid.unit_cell.a / 384
    axes = [np.arange(int((min(c) - 3) / step), int((max(c) + 3) / step) + 1) for c in atoms.T]
    ijk = np.stack(np.meshgrid(*axes, indexing="ij"), axis=-1).reshape(-1, 3)
    xyz = ijk * step
    keep = (cKDTree(atoms).query(xyz)[0] <= 2) & (protein.query(xyz)[0] >= 2)
    return xyz[keep], m.grid.array[tuple(ijk[keep].T)].copy()


def main():
    path = Path("data/raw/RCSBPDB/7OJH/7OJH.cif")
    if digest(path) != PINS["RCSBPDB/7OJH/7OJH.cif"]:
        raise ValueError("changed structure")
    s = gemmi.read_structure(str(path))
    chains = [s[0][k] for k in "AB"]
    a, b = matched(*[{r.seqid.num: list(r["CA"][0].pos) for r in c if "CA" in r} for c in chains])
    swap, err = exchange(a, b)
    if len(a) != 569 or err > 5:
        raise ValueError("poor chain correspondence")
    op = s.ncs[0].tr
    direct = a @ np.array(op.mat.tolist()).T + op.vec.tolist()
    protein = cKDTree(
        [
            list(x.pos)
            for c in chains
            for r in c
            if r.het_flag == "A"
            for x in r
            if x.occ > 0 and not x.element.is_hydrogen
        ]
    )
    rings = [
        np.array([list(c["439"][0][name][0].pos) for name in "CG CD1 CD2 CE1 CE2 CZ".split()])
        for c in chains
    ]
    ref = Chem.SDMolSupplier(str(BASE / "control2/observed.sdf"))[0]
    original = ref.GetConformer().GetPositions()
    ligand = next(r for r in chains[0] if r.name == "TTC" and r.seqid.num == 702)
    if (
        len(original) != 31
        or cKDTree(original).query([list(a.pos) for a in ligand])[0].max() > 0.001
    ):
        raise ValueError("reference coordinates changed")
    alt = Chem.Mol(ref)
    alt.GetConformer().SetPositions(np.ascontiguousarray(swap(original)))
    points, values = mask(np.vstack((original, swap(original))), protein)
    summary = dict(
        map_sha256=SHA,
        matched_ca=len(a),
        exchange_rmse_A=err,
        rejected_direct_ncs_rmse_A=float(np.sqrt(((direct - b) ** 2).sum(1).mean())),
        reference_separation_A=pose_error(ref, alt),
        voxels=len(points),
        sources={},
        methods={},
    )
    rows = []

    def measure(method, i, mol):
        if mol is None:
            raise ValueError("invalid pose")
        mol = Chem.RemoveHs(mol)
        primary = pose_error(mol, ref)
        alternate = pose_error(mol, alt)
        xyz = mol.GetConformer().GetPositions()
        z = np.array([at.GetAtomicNum() for at in mol.GetAtoms()])
        row = dict(
            method=method,
            rank=i,
            deposited_A=primary,
            proxy_A=alternate,
            nearest_A=min(primary, alternate),
            centroid_distance_A=float(np.linalg.norm(xyz.mean(0) - original.mean(0))),
            minimum_protein_distance_A=float(protein.query(xyz)[0].min()),
        )
        for chain, ring in zip("AB", rings, strict=True):
            row[f"Phe439_{chain}_minimum_A"] = float(cdist(xyz, ring).min())
        for sigma in (0.8, 1.0, 1.3):
            try:
                row[f"density_r_sigma_{sigma}"] = density_score(points, values, xyz, z, sigma)
            except ValueError:
                row[f"density_r_sigma_{sigma}"] = None
        rows.append(row)

    measure("Deposited", 0, ref)
    measure("Chain-exchange proxy", 0, alt)

    sources = {
        "Vina": "control2/vina.sdf",
        "GNINA": "control2/gnina.sdf",
        "AutoDock-GPU": "adgpu/poses.sdf",
        "DiffDock-L 1729": "diffdock/poses.sdf",
        "DiffDock-L 1730": "diffdock-1730/poses.sdf",
    }
    for method, name in sources.items():
        path = BASE / name
        if not path.exists():
            summary["methods"][method] = "unavailable"
            continue
        summary["sources"][method] = digest(path)
        for i, m in enumerate(Chem.SDMolSupplier(str(path)), 1):
            measure(method, i, m)
        group = [r for r in rows if r["method"] == method]
        info = dict(n=len(group))
        for k in ("deposited_A", "proxy_A", "nearest_A"):
            g = [r[k] for r in group]
            info[k] = dict(top=g[0], best=min(g), under_2=sum(x < 2 for x in g))
        summary["methods"][method] = info
    out = BASE / "orientation"
    out.mkdir(exist_ok=True)
    with (out / "poses.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)
    (out / "audit.json").write_text(json.dumps(summary, indent=2, allow_nan=False))
    print(json.dumps(summary))


if __name__ == "__main__":
    main()
