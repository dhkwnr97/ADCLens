import io
import tarfile

import pytest

from adclens.contacts import contacts, select_pairs


def test_single_domain_not_paired():
    r = dict(
        agtypes="PROTEIN",
        ab_ag_cluster="4",
        PDB_ID="x",
        cif_file="x",
        agchains="A",
        Hchain="B",
        Lchain="",
        ab_ag_split="train",
    )
    assert not select_pairs([r], 1, 1)


def test_streamed_archive_rejects_missing_members(tmp_path, monkeypatch):
    p = tmp_path / "test.tar.gz"
    with tarfile.open(p, "w:gz") as t:
        info = tarfile.TarInfo("abag_split.csv")
        info.size = 2
        t.addfile(info, io.BytesIO(b"x\n"))
    from adclens.io import digest

    monkeypatch.setattr("adclens.contacts.ARCHIVE_SHA", digest(p))
    with pytest.raises(ValueError, match="incomplete"):
        contacts(p, tmp_path)
