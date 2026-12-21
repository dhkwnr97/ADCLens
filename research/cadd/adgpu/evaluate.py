"""Recover the AutoDock-GPU energy order before reading the experimental reference."""

import json
import xml.etree.ElementTree as ET
from pathlib import Path

from rdkit import Chem
from redock import score


def verify_coordinates(order):
    """Check all heavy-atom coordinates against the DLG even for tied scores."""
    runs = {}
    for line in Path("control.dlg").read_text().splitlines():
        if line.startswith("DOCKED: USER    Run ="):
            run = int(line.split()[-1])
            runs[run] = []
        if line.startswith("DOCKED: ATOM") and line.split()[-1] != "HD":
            runs[run].append(tuple(map(float, line[38:62].split())))
    for index, mol in zip(order, Chem.SDMolSupplier("poses.sdf"), strict=True):
        xyz = [tuple(row) for row in mol.GetConformer().GetPositions().round(3)]
        if len(xyz) != 31 or sorted(xyz) != sorted(runs[index]):
            raise ValueError(f"Heavy-atom coordinate mismatch in run {index}")


def main():
    xml = ET.parse("control.xml")
    runs = xml.findall("./runs/run")
    order = [int(run.attrib["id"]) for run in runs]
    energies = [float(run.findtext("free_NRG_binding")) for run in runs]
    poses = list(Chem.SDMolSupplier("raw.sdf", removeHs=False))
    if len(poses) != 9 or sorted(order) != list(range(1, 10)) or energies != sorted(energies):
        raise ValueError("Expected nine energy-ordered XML runs and nine exported poses")
    # Meeko exports all DLG poses in run order. Preserve XML order for rounded ties.
    with Chem.SDWriter("poses.sdf") as writer:
        for rank, (index, energy) in enumerate(zip(order, energies, strict=True), 1):
            mol = poses[index - 1]
            if mol is None or json.loads(mol.GetProp("meeko"))["free_energy"] != energy:
                raise ValueError("DLG to XML run mismatch")
            mol.SetIntProp("run_id", index)
            mol.SetIntProp("rank", rank)
            mol.SetDoubleProp("ad4_kcal_mol", energy)
            writer.write(mol)

    verify_coordinates(order)
    ref = Chem.SDMolSupplier("../control2/observed.sdf")[0]
    result = score("poses.sdf", ref)
    result.update(
        pdb="7OJH",
        ligand="A:TTC702",
        seed=int(xml.findtext("seed")),
        engine="AutoDock-GPU " + xml.findtext("version"),
        arguments=xml.findtext("arguments"),
        run_ids=order,
        ad4_kcal_mol=energies,
        under_2A=sum(value < 2 for value in result["rmsd_A"]),
    )
    report = json.dumps(result, indent=2, allow_nan=False)
    Path("pose.json").write_text(report + "\n")
    print(report)


if __name__ == "__main__":
    main()
