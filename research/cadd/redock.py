"""A fixed, retrospective 7OJH pose-recovery control. No screening or affinity inference."""

import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import gemmi
from rdkit import Chem
from rdkit.Chem import rdMolAlign
from vina import Vina

PINS = {
    "RCSBPDB/7OJH/7OJH.cif": "066b2773ec4a623723e0e067337d8fb6a049b8a49ed31d7750aa506e47919d79",
    "RCSBPDB/ligands/TTC_ideal.sdf": "e0bc17235f0fc374e616121a5a6cbf86e1f05af043726b30227f6e6bfbdfa4a1",
    "RCSBCCD/TTC.cif": "67d04ada93e58794787c204b2fff8ab743d4eb3a484aef388961333b5b14be9b",
}


def pose_error(pose, reference):
    # The neutral BEN record retains an explicit imine hydrogen after default removal.
    x, y = map(Chem.RemoveAllHs, (pose, reference))
    if Chem.MolToSmiles(x, isomericSmiles=True) != Chem.MolToSmiles(y, isomericSmiles=True):
        raise ValueError("different ligand graphs")
    return rdMolAlign.CalcRMS(x, y)


def write(mol, name):
    with Chem.SDWriter(name) as f:
        f.write(mol)


def prepare(root):
    for path, sha in PINS.items():
        if hashlib.sha256((root / path).read_bytes()).hexdigest() != sha:
            raise ValueError(f"changed source {path}")
    structure, ideal, ccd = [str(root / p) for p in PINS]
    s = gemmi.read_structure(structure)
    ref = gemmi.cif.read(ccd).sole_block()
    ordered = list(ref.find(["_chem_comp_atom.atom_id", "_chem_comp_atom.type_symbol"]))
    ligand = Chem.SDMolSupplier(ideal, removeHs=False)[0]
    if [a.GetSymbol() for a in ligand.GetAtoms()] != [r[1] for r in ordered]:
        raise ValueError("CCD atom order changed")
    xyz = {
        a.name: list(a.pos)
        for c in s[0]
        if c.name == "A"
        for r in c
        if r.name == "TTC" and r.seqid.num == 702
        for a in r
        if a.occ > 0
    }
    if len(xyz) != 31:
        raise ValueError("incomplete reference ligand")
    observed = Chem.Mol(ligand)
    for i, (name, element) in enumerate(ordered):
        if element != "H":
            observed.GetConformer().SetAtomPosition(i, xyz[name])
    observed = Chem.RemoveHs(observed)
    for bond in observed.GetBonds():
        conf = observed.GetConformer()
        if (
            not 1.0
            < conf.GetAtomPosition(bond.GetBeginAtomIdx()).Distance(
                conf.GetAtomPosition(bond.GetEndAtomIdx())
            )
            < 1.9
        ):
            raise ValueError("check CCD and component atom mapping")
    write(observed, "observed.sdf")
    write(ligand, "independent-start.sdf")
    s.remove_ligands_and_waters()
    s.remove_alternative_conformations()
    s.write_pdb("protein.pdb")
    center = observed.GetConformer().GetPositions().mean(axis=0).round(3).tolist()
    return observed, center


def run(*command):
    subprocess.run(command, check=True)


def score(file, ref):
    errors = []
    for mol in Chem.SDMolSupplier(file):
        if mol is None:
            raise ValueError("unreadable pose")
        errors.append(pose_error(mol, ref))
    if not errors:
        raise ValueError("empty pose output")
    return dict(n=len(errors), rmsd_A=errors, top_one_under_2A=errors[0] < 2, best_A=min(errors))


def main(out):
    root = Path("data/raw").resolve()
    out.mkdir(parents=True, exist_ok=False)
    os.chdir(out)
    ref, center = prepare(root)
    run_engines(ref, center, "7OJH", "A:TTC702", PINS)


def run_engines(ref, center, pdb, ligand, pins):
    run("mk_prepare_receptor.py", "--read_pdb", "protein.pdb", "-o", "receptor", "-p")
    run("mk_prepare_ligand.py", "-i", "independent-start.sdf", "-o", "input.pdbqt")
    seed = 1729
    v = Vina(sf_name="vina", cpu=2, seed=seed)
    v.set_receptor("receptor.pdbqt")
    v.set_ligand_from_file("input.pdbqt")
    v.compute_vina_maps(center=center, box_size=[24, 24, 24])
    v.dock(exhaustiveness=4, n_poses=9)
    v.write_poses("vina.pdbqt", n_poses=9, energy_range=100)
    run("mk_export.py", "vina.pdbqt", "-s", "vina.sdf")
    result = dict(
        pdb=pdb,
        ligand=ligand,
        source_sha256=pins,
        center=center,
        box_A=24,
        seed=seed,
        exhaustiveness=4,
        requested_modes=9,
        vina=score("vina.sdf", ref),
    )
    Path("pose.json").write_text(json.dumps(result, indent=2))
    exe = shutil.which("gnina.cuda12.8.static") or "gnina"
    run(
        exe,
        "--receptor",
        "receptor.pdbqt",
        "--ligand",
        "independent-start.sdf",
        "--out",
        "gnina.sdf",
        "--cnn_scoring",
        "rescore",
        "--seed",
        str(seed),
        "--num_modes",
        "9",
        "--cpu",
        "2",
        "--exhaustiveness",
        "4",
        *[
            arg
            for axis, x in zip("xyz", center, strict=True)
            for arg in (f"--center_{axis}", str(x), f"--size_{axis}", "24")
        ],
    )
    result["gnina"] = score("gnina.sdf", ref)
    Path("pose.json").write_text(json.dumps(result, indent=2))
    print(json.dumps(result))


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve())
