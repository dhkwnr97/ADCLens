import unittest

from rdkit import Chem
from rdkit.Geometry import Point3D
from redock import pose_error


class PoseTests(unittest.TestCase):
    def test_translation_must_not_be_fitted_away(self):
        r = Chem.MolFromSmiles("CCC")
        c = Chem.Conformer(3)
        for i in range(3):
            c.SetAtomPosition(i, Point3D(i, 0, 0))
        r.AddConformer(c)
        p = Chem.Mol(r)
        for i in range(3):
            p.GetConformer().SetAtomPosition(i, Point3D(2 - i, 3, 4))
        self.assertAlmostEqual(pose_error(p, r), 5.0)
        with self.assertRaises(ValueError):
            pose_error(Chem.MolFromSmiles("CC"), r)

    def test_explicit_hydrogen_does_not_change_heavy_atom_error(self):
        m = Chem.MolFromSmiles("N=C(N)c1ccccc1")
        conf = Chem.Conformer(m.GetNumAtoms())
        for i in range(m.GetNumAtoms()):
            conf.SetAtomPosition(i, Point3D(i, 0, 0))
        m.AddConformer(conf)
        self.assertAlmostEqual(pose_error(Chem.AddHs(m), m), 0.0)

    def test_enantiomer_mismatch(self):
        with self.assertRaisesRegex(ValueError, "different ligand"):
            pose_error(Chem.MolFromSmiles("N[C@](F)(Cl)Br"), Chem.MolFromSmiles("N[C@@](F)(Cl)Br"))
