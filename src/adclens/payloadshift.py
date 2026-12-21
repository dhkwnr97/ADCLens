"""Role-aware chemical identity and calculated descriptors. No pharmacokinetic inference."""

from functools import lru_cache

from rdkit import Chem, rdBase
from rdkit.Chem import Crippen, Descriptors, rdFingerprintGenerator, rdMolDescriptors
from rdkit.Chem.MolStandardize import rdMolStandardize
from rdkit.Chem.Scaffolds.MurckoScaffold import MurckoScaffoldSmiles

MORGAN = rdFingerprintGenerator.GetMorganGenerator(radius=2, fpSize=2048, includeChirality=True)
ROLES = {"payload", "linker", "free_drug", "catabolite", "linker_payload"}
FEATURES = ("mw", "tpsa", "hbd", "hba", "charge", "clogp", "rotatable")


@lru_cache(4096)
def _molecule(raw: str):
    if not raw or len(raw) > 4096 or any(c.isspace() for c in raw) or "|" in raw:
        raise ValueError("INVALID_SMILES")
    with rdBase.BlockLogs():
        mol = Chem.MolFromSmiles(raw)
        if mol is None or any(a.GetAtomicNum() == 0 for a in mol.GetAtoms()):
            raise ValueError("INVALID_SMILES")
        parent = rdMolStandardize.FragmentParent(mol)
        Chem.SanitizeMol(parent)
    return dict(
        canonical=Chem.MolToSmiles(mol),
        parent=Chem.MolToSmiles(parent),
        fragments=len(Chem.GetMolFrags(mol)),
        scaffold=MurckoScaffoldSmiles(mol=parent) or None,
        unassigned=sum(
            s.specified == Chem.StereoSpecified.Unspecified for s in Chem.FindPotentialStereo(mol)
        ),
        mw=Descriptors.MolWt(parent),
        tpsa=rdMolDescriptors.CalcTPSA(parent),
        hbd=rdMolDescriptors.CalcNumHBD(parent),
        hba=rdMolDescriptors.CalcNumHBA(parent),
        charge=Chem.GetFormalCharge(parent),
        clogp=Crippen.MolLogP(parent),
        rotatable=rdMolDescriptors.CalcNumRotatableBonds(parent),
        bits=tuple(MORGAN.GetFingerprint(parent).GetOnBits()),
        rdkit=rdBase.rdkitVersion,
    )


def describe(raw: str, role: str):
    if role not in ROLES:
        raise ValueError("UNKNOWN_ROLE")
    return dict(role=role, raw_smiles=raw, **_molecule(raw))


def similarity(a, b):
    if a["role"] != b["role"]:
        raise ValueError("incompatible chemical species")
    x, y = set(a["bits"]), set(b["bits"])
    return len(x & y) / len(x | y)
