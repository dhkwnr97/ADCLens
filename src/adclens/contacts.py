"""SAbDab2 paired-chain adapter and position-based contact controls."""

import csv
import io
import json
import tarfile
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from Bio.PDB.MMCIF2Dict import MMCIF2Dict
from sklearn.metrics import average_precision_score

from .fabsite import geometry
from .io import digest, save, table


def region(n: int):
    for i, (a, b) in enumerate([(27, 38), (56, 65), (105, 117)], 1):
        if a <= n <= b:
            return f"CDR{i}"
    return "FR"


def select_pairs(rows, n_train, n_test):
    sides = {"train": set(), "test": set()}
    eligible = []
    for r in rows:
        if r["ab_ag_split"] not in sides or not r["ab_ag_cluster"]:
            raise ValueError("invalid official split")
        sides[r["ab_ag_split"]].add(r["ab_ag_cluster"])
        chains = {r["Hchain"], r["Lchain"], r["agchains"]}
        if r["agtypes"] == "PROTEIN" and all(chains) and len(chains) == 3:
            eligible.append(r)
    if sides["train"] & sides["test"]:
        raise ValueError("official group overlap")
    counts = {"train": n_train, "test": n_test}
    seen = set()
    chosen = {}
    for r in sorted(eligible, key=lambda x: x["cif_file"]):
        s = r["ab_ag_split"]
        guards = {
            (k, r[k])
            for k in ("ab_ag_cluster", "PDB_ID", "HEAVY_ID", "LIGHT_ID", "agclusters")
            if r.get(k)
        }
        if counts[s] > 0 and not seen & guards:
            seen.update(guards)
            chosen[r["cif_file"]] = r
            counts[s] -= 1
    return chosen


def _number(residues, r):
    output = []
    for role, chain in [("heavy", "H"), ("light", "L")]:
        rr = [v for v in residues if v["role"] == role and v["observed"]]
        seq = "".join(v["aa"] for v in rr)
        numbering = json.loads(r[f"V{chain}_numbering_list"])
        part = "".join(a for a, _ in numbering)
        if part != r[f"V{chain}_numerable_seq"] or not part:
            raise ValueError("numbering mismatch")
        if seq.count(part) == 1:
            start = seq.index(part)
            rr = rr[start : start + len(part)]
        elif part.count(seq) == 1:
            start = part.index(seq)
            numbering = numbering[start : start + len(seq)]
        else:
            raise ValueError("unresolved sequence map")
        for v, (aa, (pos, ins)) in zip(rr, numbering, strict=True):
            if aa != v["aa"]:
                raise ValueError("amino acid mismatch")
            output.append(
                dict(
                    **v,
                    imgt=str(pos) + ins.strip(),
                    region=region(pos),
                    structure=r["cif_file"],
                    split=r["ab_ag_split"],
                    cluster=r["ab_ag_cluster"],
                )
            )
    return output


def _score(rows):
    # Features use only chain, IMGT position and residue identity.
    train = [r for r in rows if r["split"] == "train" and r["contact_45"] is not None]
    test = [r for r in rows if r["split"] == "test"]
    if not train or not test:
        raise ValueError("no usable train or evaluation structures")
    stats = defaultdict(Counter)
    for r in train:
        key = r["role"], r["imgt"]
        for k in [key, (*key, r["aa"])]:
            stats[k][r["contact_45"]] += 1
    prior = np.mean([r["contact_45"] for r in train])
    structures = defaultdict(list)
    for r in test:
        key = r["role"], r["imgt"]
        pos = stats[key]
        aa = stats[(*key, r["aa"])]
        r["position_score"] = float((pos[True] + 5 * prior) / (pos.total() + 5))
        r["sequence_score"] = (aa[True] + 5 * r["position_score"]) / (aa.total() + 5)
        if r["contact_45"] is not None:
            structures[r["structure"]].append(r)
    per = []
    for name, block in structures.items():
        n = sum(r["contact_45"] for r in block)
        top = sorted(block, key=lambda r: -r["sequence_score"])[:20]
        per.append(
            dict(
                structure=name,
                n_contacts=n,
                recall_at_20=sum(r["contact_45"] for r in top) / n if n else None,
            )
        )
    metrics = {"train_residues": len(train), "test_residues": len(test), "per_structure": per}
    for cutoff in ("contact_45", "contact_50"):
        observed = [r for r in test if r[cutoff] is not None]
        if not observed:
            raise ValueError("no evaluable contact labels")
        y = [r[cutoff] for r in observed]
        metrics[cutoff] = {
            "n": len(y),
            "masked": len(test) - len(y),
            "positive_fraction": float(np.mean(y)),
            **{
                key: float(average_precision_score(y, [r[key] for r in observed]))
                if any(y)
                else None
                for key in ("position_score", "sequence_score")
            },
        }
    return metrics, test


ARCHIVE_SHA = "1bc39e5c132e4690edf67cdecf49ba1638afe376dd718bd5c265f08cb0413ddd"


def contacts(archive: Path, out: Path, n_train=64, n_test=24):
    if digest(archive) != ARCHIVE_SHA:
        raise ValueError("SAbDab2 v0.3.0 SHA-256 mismatch")
    if min(n_train, n_test) < 1:
        raise ValueError("positive pilot sizes required")
    names = set()
    meta = []
    with tarfile.open(archive, "r|gz") as tf:
        for m in tf:
            if not m.isfile():
                continue
            name = Path(m.name).name
            if name in names:
                raise ValueError("duplicate archive member")
            names.add(name)
            if name == "abag_split.csv":
                reader = csv.DictReader(line.decode("utf-8-sig") for line in tf.extractfile(m))
                fields = "ab_ag_split ab_ag_cluster agtypes agchains agclusters PDB_ID HEAVY_ID LIGHT_ID Hchain Lchain cif_file VH_numbering_list VL_numbering_list VH_numerable_seq VL_numerable_seq".split()
                meta = [{k: r[k] for k in fields} for r in reader]
    if not {"ab_split.csv", "README.md", "abag_split.csv"} <= names or not meta:
        raise ValueError("incomplete SAbDab archive")
    chosen = select_pairs(meta, n_train, n_test)
    if chosen.keys() - names:
        raise ValueError("official split references missing files")
    save(
        out / "contact_split.json",
        dict(
            sha256=ARCHIVE_SHA,
            requested=[n_train, n_test],
            files={k: [v["ab_ag_split"], v["ab_ag_cluster"]] for k, v in chosen.items()},
        ),
    )
    rows = []
    rejected = []
    with tarfile.open(archive, "r|gz") as tf:
        for m in tf:
            name = Path(m.name).name
            if name not in chosen:
                continue
            r = chosen[name]
            try:
                d = MMCIF2Dict(io.StringIO(tf.extractfile(m).read().decode()))
                residues = geometry(d, r["Hchain"], r["Lchain"], r["agchains"], sasa=False)
                rows.extend(_number(residues, r))
            except (KeyError, ValueError) as e:
                rejected.append({"structure": name, "reason": str(e)})
    if rejected:
        table(out / "rejected.tsv", rejected)
    metrics, test = _score(rows)
    metrics.update(
        archive_entries=len(meta),
        paired_entries=sum(bool(r["Hchain"] and r["Lchain"]) for r in meta),
        paired_with_antigen=sum(bool(r["Hchain"] and r["Lchain"] and r["agtypes"]) for r in meta),
        selected=len(chosen),
        rejected=len(rejected),
        used=dict(Counter(chosen[k]["ab_ag_split"] for k in {r["structure"] for r in rows})),
    )
    table(out / "contact_scores.parquet", test)
    save(out / "metrics.json", metrics)
    return metrics
