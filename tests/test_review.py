import pytest

from adclens.assays import _file, _source
from adclens.contacts import _score


def test_score_masks_by_cutoff():
    base = dict(role="heavy", aa="K", imgt="31", structure="s")
    rows = [
        dict(base, split=split, contact_45=x, contact_50=y)
        for split in ("train", "test")
        for x, y in [(True, True), (False, False), (None, True)]
    ]
    m, _ = _score(rows)
    assert m["train_residues"] == 2
    assert m["contact_45"]["n"] == 2 and m["contact_50"]["n"] == 3
    assert m["contact_45"]["positive_fraction"] == 0.5


def test_reject_linked_sources_before_digest(tmp_path, monkeypatch):
    root = tmp_path / "safe"
    root.mkdir()
    src = tmp_path / "external"
    src.mkdir()
    (src / "test.csv").write_text("outside")
    try:
        (root / "AID1346986").symlink_to(src, target_is_directory=True)
    except OSError:
        # Windows can exercise the same escape via a directory junction without elevation.
        winapi = pytest.importorskip("_winapi")
        winapi.CreateJunction(str(src), str(root / "AID1346986"))
    monkeypatch.setattr("adclens.assays.digest", lambda p: pytest.fail("read outside root"))
    with pytest.raises(ValueError):
        _file(root, 1346986)
    with pytest.raises(ValueError):
        _source(root, "AID*/*.csv", "invalid")


def test_source_parent_escape(tmp_path, monkeypatch):
    root = tmp_path / "root"
    root.mkdir()
    (tmp_path / "outside.csv").write_text("unrelated")
    monkeypatch.setattr("adclens.assays.digest", lambda p: pytest.fail("read outside root"))
    with pytest.raises(ValueError):
        _source(root, "../*.csv", "invalid")


def test_unrecognized_archive(tmp_path):
    from adclens.contacts import contacts

    p = tmp_path / "archive"
    p.write_bytes(b"unexpected")
    with pytest.raises(ValueError, match="SHA-256"):
        contacts(p, tmp_path)
