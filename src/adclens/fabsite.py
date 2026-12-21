"""Observed contacts in a user-selected protein assembly, with author-chain maps."""

import gzip
from pathlib import Path

import numpy as np
from Bio.PDB import ShrakeRupley
from Bio.PDB.Atom import Atom
from Bio.PDB.Chain import Chain
from Bio.PDB.MMCIF2Dict import MMCIF2Dict
from Bio.PDB.Model import Model
from Bio.PDB.Residue import Residue
from Bio.SeqUtils import seq1
from scipy.spatial import cKDTree

SIDECHAINS = {
    "ALA": "CB",
    "ARG": "CB CG CD NE CZ NH1 NH2",
    "ASN": "CB CG OD1 ND2",
    "ASP": "CB CG OD1 OD2",
    "CYS": "CB SG",
    "GLN": "CB CG CD OE1 NE2",
    "GLU": "CB CG CD OE1 OE2",
    "GLY": "",
    "HIS": "CB CG ND1 CD2 CE1 NE2",
    "ILE": "CB CG1 CG2 CD1",
    "LEU": "CB CG CD1 CD2",
    "LYS": "CB CG CD CE NZ",
    "MET": "CB CG SD CE",
    "PHE": "CB CG CD1 CD2 CE1 CE2 CZ",
    "PRO": "CB CG CD",
    "SER": "CB OG",
    "THR": "CB OG1 CG2",
    "TRP": "CB CG CD1 CD2 NE1 CE2 CE3 CZ2 CZ3 CH2",
    "TYR": "CB CG CD1 CD2 CE1 CE2 CZ OH",
    "VAL": "CB CG1 CG2",
}


def load_cif(path: Path):
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rt", encoding="utf-8") as f:
        return MMCIF2Dict(f)


def _sasa(atoms):
    """Use the same selected atoms and probe for isolated chains and the complex."""
    model = Model(0)
    residues = {}
    for (chain, i), aa in atoms.items():
        if not aa:
            continue
        if chain not in model:
            model.add(Chain(chain))
        r = Residue((" ", i, " "), "UNK", " ")
        residues[chain, i] = r
        model[chain].add(r)
        for j, (name, (_, _, xyz, element)) in enumerate(aa.items()):
            r.add(Atom(name, xyz, 0, 1, " ", name, j, element=element))
    sr = ShrakeRupley(probe_radius=1.4, n_points=100)
    for c in model:
        sr.compute(c, level="R")
    isolated = {k: float(r.sasa) for k, r in residues.items()}
    sr.compute(model, level="R")
    return {k: (isolated[k], float(r.sasa)) for k, r in residues.items()}


def geometry(d: dict, heavy: str, light: str, antigen: str, *, sasa=True, model="1"):
    """Distances in Å. Antigen residues use both Fab chains as their partner."""
    roles = {heavy: "heavy", light: "light", antigen: "antigen"}
    if len(roles) != 3 or not all(roles):
        raise ValueError("three distinct author chains are required")
    info, atoms = {}, {}
    labels = {}
    n = len(d["_atom_site.auth_asym_id"])

    def get(field, i, default=None):
        col = d.get("_atom_site." + field)
        return col[i] if col is not None else default

    for i in range(n):
        ch = get("auth_asym_id", i)
        if (
            ch not in roles
            or get("pdbx_PDB_model_num", i, "1") != model
            or get("group_PDB", i, "ATOM") != "ATOM"
        ):
            continue
        label = get("label_asym_id", i)
        if labels.setdefault(ch, label) != label:
            raise ValueError("ambiguous author chain")
        key = ch, int(get("label_seq_id", i))
        info[key] = (
            label,
            get("auth_seq_id", i),
            get("pdbx_PDB_ins_code", i),
            get("label_comp_id", i),
        )
        aa = atoms.setdefault(key, {})
        element = get("type_symbol", i).upper()
        occ = float(get("occupancy", i))
        if element in {"H", "D", "T"} or not 0 < occ <= 1:
            continue
        name = get("label_atom_id", i)
        xyz = np.array([get("Cartn_" + axis, i) for axis in "xyz"], dtype=float)
        if not np.isfinite(xyz).all():
            raise ValueError("non-finite coordinate")
        rank = (-occ, get("label_alt_id", i, "."))
        if name not in aa or rank < aa[name][:2]:
            aa[name] = (*rank, xyz, element)
    if {c for (c, _), a in atoms.items() if a} != roles.keys():
        raise ValueError("missing mapped chain or model")
    # Assembly sequence scheme retains residues with no atom rows.
    prefix = "_pdbx_poly_seq_scheme."
    reverse = {v: k for k, v in labels.items()}
    for j, label in enumerate(d.get(prefix + "asym_id", [])):
        if label in reverse:
            key = reverse[label], int(d[prefix + "seq_id"][j])
            info.setdefault(
                key,
                (
                    label,
                    d[prefix + "auth_seq_num"][j],
                    d[prefix + "pdb_ins_code"][j],
                    d[prefix + "mon_id"][j],
                ),
            )
            atoms.setdefault(key, {})
    areas = _sasa(atoms) if sasa else {}
    trees = {
        is_ag: cKDTree(
            [v[2] for (ch, _), a in atoms.items() if (ch == antigen) == is_ag for v in a.values()]
        )
        for is_ag in (True, False)
    }
    result = []
    for key in sorted(atoms, key=lambda k: (list(roles).index(k[0]), k[1])):
        ch, pos = key
        label, auth, ins, comp = info[key]
        group = atoms[key]
        partner = trees[ch != antigen]
        dist = float(partner.query([v[2] for v in group.values()])[0].min()) if group else None
        site = {"LYS": "NZ", "CYS": "SG"}.get(comp)
        complete = (
            comp in SIDECHAINS and set(("N CA C O " + SIDECHAINS[comp]).split()) <= group.keys()
        )
        iso, bound = areas.get(key, (None, None))
        result.append(
            dict(
                role=roles[ch],
                auth_chain=ch,
                label_chain=label,
                label_seq=pos,
                auth_seq=auth,
                insertion=None if ins in (".", "?") else ins,
                aa=seq1(comp),
                observed=bool(group),
                distance=dist,
                complete_heavy_atoms=complete,
                contact_45=True if group and dist <= 4.5 else False if complete else None,
                contact_50=True if group and dist <= 5 else False if complete else None,
                site_atom=site,
                site_distance=float(partner.query(group[site][2])[0]) if site in group else None,
                isolated_sasa=iso,
                complex_sasa=bound,
                delta_sasa=iso - bound if iso is not None else None,
            )
        )
    return result
