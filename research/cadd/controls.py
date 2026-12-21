"""Run the historical known-site comparison on two independent X-ray controls."""

import hashlib
import os
import sys
from pathlib import Path

import gemmi
from rdkit import Chem
from redock import run_engines, write

PINS = {
    "1STP.cif": "32b75c8bfbdf8b9827d23fc9abfba97189bcedcdf5e0ba4fab8e56ae443290a6",
    "3PTB.cif": "953ffa142f192e478f087f99651f3c87a0053bb51ef2355cc2b102bca8712f9e",
    "BEN.cif": "a7ce813cbbac599168d4772f635ae23d7c6edb4d83a9891ebabcbe9e8bb66849",
    "BEN.sdf": "1f964592885e65e95b52e96849134d710ab6622c2d1b9be0886d2379cdd4050a",
    "BTN.cif": "9fff069dc9e0387d49c3ef62cab0867a10dae56274931a779fb87f377b9c11ea",
    "BTN.sdf": "3fecadcb5566b585d0129c7913d4d3a4f8b0bf789c80cc07404bb695727f24bf",
}


def main(code, output):
    ligand, number, count = {"1STP": ("BTN", 300, 4), "3PTB": ("BEN", 1, 1)}[code]
    folder = Path("data/external/controls").resolve()
    pins = {f: PINS[f] for f in [code + ".cif", ligand + ".cif", ligand + ".sdf"]}
    for f, sha in pins.items():
        if hashlib.sha256((folder / f).read_bytes()).hexdigest() != sha:
            raise ValueError(f"Unexpected input {f}")
    structure = gemmi.read_structure(str(folder / (code + ".cif")))
    if len(structure[0]) != count:
        raise ValueError("Incomplete assembly")
    (residue,) = [r for r in structure[0]["A"] if r.name == ligand and r.seqid.num == number]
    xyz = {a.name: list(a.pos) for a in residue if a.occ == 1}
    ccd = gemmi.cif.read(str(folder / (ligand + ".cif"))).sole_block()
    atoms = list(ccd.find(["_chem_comp_atom.atom_id", "_chem_comp_atom.type_symbol"]))
    start = Chem.SDMolSupplier(str(folder / (ligand + ".sdf")), removeHs=False)[0]
    if [a.GetSymbol() for a in start.GetAtoms()] != [row[1] for row in atoms]:
        raise ValueError("Unexpected CCD order")
    observed = Chem.Mol(start)
    if set(xyz) != {name for name, element in atoms if element != "H"}:
        raise ValueError("Ligand atom mismatch")
    for i, (name, element) in enumerate(atoms):
        if element != "H":
            observed.GetConformer().SetAtomPosition(i, xyz[name])
    params = Chem.RemoveHsParameters()
    params.removeDefiningBondStereo = True
    observed = Chem.RemoveHs(observed, params)
    if observed.GetNumAtoms() != len(xyz):
        raise ValueError("Heavy atom mismatch")
    structure.remove_ligands_and_waters()
    structure.remove_alternative_conformations()
    for i, chain in enumerate(structure[0]):
        chain.name = "ABCD"[i]
    output.mkdir(parents=True, exist_ok=False)
    os.chdir(output)
    structure.write_pdb("protein.pdb")
    write(start, "independent-start.sdf")
    write(observed, "observed.sdf")
    center = observed.GetConformer().GetPositions().mean(0).round(3).tolist()
    run_engines(observed, center, code, f"A:{ligand}{number}", pins)


if __name__ == "__main__":
    main(sys.argv[1], Path(sys.argv[2]))
