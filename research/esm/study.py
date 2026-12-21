"""Read the official training partition only. Keep sequences and coordinates in memory."""

import csv
import hashlib
import io
import tarfile
from collections import Counter
from pathlib import Path

from Bio.PDB.MMCIF2Dict import MMCIF2Dict

from adclens.contacts import ARCHIVE_SHA, _number
from adclens.fabsite import geometry
from adclens.io import digest

ARCHIVE = Path("data/raw/SAbDab2_v0.3.0/splits.tar.gz")
GUARDS = (
    "PDB_ID ab_ag_cluster ab_cluster HEAVY_ID LIGHT_ID agclusters "
    "VH_numerable_seq VL_numerable_seq agresolvedseqs"
).split()


def select(rows, fit, dev):
    """Choose globally distinct complexes in a fixed order independent of labels."""
    groups = {"train": set(), "test": set()}
    eligible = []
    for r in rows:
        side = r["ab_ag_split"]
        if side not in groups or not r["ab_ag_cluster"]:
            raise ValueError("invalid official split")
        groups[side].add(r["ab_ag_cluster"])
        chains = {r["Hchain"], r["Lchain"], r["agchains"]}
        if (
            side == "train"
            and r["agtypes"] == "PROTEIN"
            and len(chains) == 3
            and all(chains)
            and "/" not in r["agchains"]
            and all(r[k] for k in GUARDS)
        ):
            eligible.append(r)
    if groups["train"] & groups["test"]:
        raise ValueError("official group overlap")
    selected = {}
    seen = set()
    for r in sorted(eligible, key=lambda r: hashlib.sha256(r["cif_file"].encode()).digest()):
        keys = {("sequence" if k.endswith(("seq", "seqs")) else k, r[k]) for k in GUARDS}
        if keys.isdisjoint(seen):
            seen.update(keys)
            selected[r["cif_file"]] = "fit" if len(selected) < fit else "dev"
            if len(selected) == fit + dev:
                return selected
    raise ValueError("insufficient distinct complexes")


def metadata(archive):
    fields = [*GUARDS, *"ab_ag_split Hchain Lchain agchains agtypes cif_file".split()]
    fields.extend(["VH_numbering_list", "VL_numbering_list"])
    with tarfile.open(archive, "r|gz") as tf:
        for m in tf:
            if m.isfile() and Path(m.name).name == "abag_split.csv":
                rows = csv.DictReader(line.decode("utf-8-sig") for line in tf.extractfile(m))
                return [{k: r[k] for k in fields} for r in rows]
    raise ValueError("missing split")


def dataset(archive=ARCHIVE):
    if digest(archive) != ARCHIVE_SHA:
        raise ValueError("wrong SAbDab2 archive")
    rows = metadata(archive)
    chosen = select(rows, 80, 24)
    samples = {r["cif_file"]: r for r in rows if r["cif_file"] in chosen}
    by_name = {}
    rejected = Counter()
    with tarfile.open(archive, "r|gz") as tf:
        for m in tf:
            name = Path(m.name).name
            if name not in chosen:
                continue
            r = samples[name]
            if r["ab_ag_split"] != "train":
                raise ValueError("unexpected test entry")
            d = MMCIF2Dict(io.StringIO(tf.extractfile(m).read().decode()))
            residues = geometry(d, r["Hchain"], r["Lchain"], r["agchains"], sasa=False)
            try:
                numbered = _number(residues, r)
            except ValueError:
                rejected[chosen[name]] += 1
                continue
            pair = []
            for role, key in [("heavy", "VH_numerable_seq"), ("light", "VL_numerable_seq")]:
                chain = [v for v in numbered if v["role"] == role]
                seq = "".join(v["aa"] for v in chain)
                if seq != r[key] or not set(seq) <= set("ACDEFGHIKLMNPQRSTVWY"):
                    break
                pair.append((seq, [v["contact_45"] for v in chain], [v["imgt"] for v in chain]))
            if len(pair) == 2:
                by_name[name] = pair
            else:
                rejected[chosen[name]] += 1
    if len(by_name) + rejected.total() != len(chosen):
        raise ValueError("missing coordinate records")
    result = {}
    for side in ["fit", "dev"]:
        names = [k for k in chosen if chosen[k] == side and k in by_name]
        result[side] = [chain for name in names for chain in by_name[name]]
    fingerprint = hashlib.sha256("\n".join(k for k in chosen if k in by_name).encode()).hexdigest()
    return result["fit"], result["dev"], dict(rejected), fingerprint
