from pathlib import Path

import pytest

from adclens.contacts import region, select_pairs
from adclens.fabsite import geometry, load_cif


def tiny():
    rows = [
        ("H", 1, "CA", "C", 0, 1),
        ("H", 1, "NZ", "N", 1, 0.9),
        ("H", 1, "NZ", "N", 4, 0.1),
        ("H", 2, "CA", "C", -5, 0),
        ("L", 1, "CA", "C", 0.6, 1),
        ("G", 1, "CA", "C", 5.5, 1),
        ("G", 1, "H", "H", 2, 1),
    ]
    fields = "auth_asym_id label_asym_id label_seq_id auth_seq_id label_comp_id label_atom_id type_symbol Cartn_x Cartn_y Cartn_z occupancy"
    return {
        "_atom_site." + k: list(col)
        for k, col in zip(
            fields.split(),
            zip(
                *[
                    (ch, ch, str(i), str(i + 10), "LYS", atom, el, str(x), "0", "0", str(o))
                    for ch, i, atom, el, x, o in rows
                ],
                strict=True,
            ),
            strict=True,
        )
    }


def test_heavy_atom_cutoff_altloc_and_missing():
    r = geometry(tiny(), "H", "L", "G", sasa=False)
    assert [x["contact_45"] for x in r] == [True, None, None, True]
    assert r[0]["site_distance"] == 4.5
    assert r[2]["contact_50"] and r[2]["site_distance"] is None
    assert r[0]["auth_seq"] == "11"


@pytest.mark.parametrize("chains", [("H", "L", "L"), ("X", "L", "G")])
def test_bad_chains_rejected(chains):
    with pytest.raises(ValueError):
        geometry(tiny(), *chains)


def test_imgt_bounds_and_leakage():
    assert [region(x) for x in [26, 27, 38, 39, 56, 65, 105, 117, 118]] == [
        "FR",
        "CDR1",
        "CDR1",
        "FR",
        "CDR2",
        "CDR2",
        "CDR3",
        "CDR3",
        "FR",
    ]
    common = dict(
        agtypes="PROTEIN",
        ab_ag_cluster="4",
        PDB_ID="x",
        cif_file="x",
        agchains="A",
        Hchain="B",
        Lchain="C",
    )
    with pytest.raises(ValueError, match="overlap"):
        select_pairs([dict(common, ab_ag_split=s) for s in ("train", "test")], 1, 1)


P = Path("data/raw/RCSBPDB/1N8Z/1N8Z-assembly1.cif.gz")


@pytest.mark.skipif(not P.exists(), reason="local assembly")
def test_herceptin_assembly():
    rows = geometry(load_cif(P), "B", "A", "C", sasa=False)
    assert len(rows) == 1041
    assert any(not r["observed"] and r["contact_45"] is None for r in rows)
    assert any(r["role"] == "antigen" and r["contact_45"] for r in rows)
