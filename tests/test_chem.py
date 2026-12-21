from pathlib import Path

import pytest

from adclens.assays import ratio, read_screens, studies
from adclens.payloadshift import describe, similarity


def test_role_parent_and_stereochemistry():
    a = describe("C[C@H](O)F.[Na+]", "payload")
    b = describe("C[C@@H](O)F", "payload")
    assert a["fragments"] == 2 and a["parent"] != b["parent"]
    assert len(a["bits"]) > 0 and max(a["bits"]) < 2048
    assert similarity(a, a) == 1 and similarity(a, b) < 1
    with pytest.raises(ValueError):
        similarity(a, describe("CCO", "linker"))
    assert describe("CC(O)F", "payload")["unassigned"] > 0


@pytest.mark.parametrize("s", ["", "CCC first", "bad", "*C", "C |abc|"])
def test_reject_malformed_smiles(s):
    with pytest.raises(ValueError):
        describe(s, "payload")


def test_ratio_requires_matching_conditions():
    a = dict(
        sid="1",
        cid="2",
        study="A",
        hours=48,
        system="x",
        unit="uM",
        endpoint="AC50",
        potency=2.0,
        arm="parent",
        flag=None,
    )
    b = {**a, "potency": 4.0, "arm": "resistant"}
    assert ratio(a, b) == 2
    for change in [
        dict(hours=72),
        dict(sid="2"),
        dict(cid=None),
        dict(unit=None),
        dict(endpoint="GI50"),
        dict(potency=None),
        dict(flag="review"),
        dict(arm="parent"),
    ]:
        assert ratio(a, {**b, **change}) is None


RAW = Path("data/raw")


@pytest.mark.skipif(not (RAW / "PubChem").exists(), reason="local evidence")
def test_reference_assays(tmp_path):
    m = read_screens(RAW / "PubChem", tmp_path)
    assert m["rows"] == 22248 and m["panel_values"] == 2244 and m["ambiguous_panel_values"] == 22
    assert m["potencies"] == 6729
    s = studies(RAW, tmp_path)
    assert s["site_design"] == 30 and s["exact_retention"] == 0 and s["format_observations"] == 66
