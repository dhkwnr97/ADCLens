"""Audit a fixed historical comparator on held-out public structures."""

import hashlib
import io
import json
import lzma
import tarfile
from collections import Counter
from pathlib import Path

import numpy as np
from Bio.Align import PairwiseAligner
from Bio.PDB.MMCIF2Dict import MMCIF2Dict
from sklearn.metrics import average_precision_score

from adclens.contacts import select_pairs

from .prepared import load
from .study import ARCHIVE, ARCHIVE_SHA, GUARDS, _number, digest, geometry, metadata, select

CACHE = Path(".local/held-out.json.xz")
OUT = Path("reports/esm")


def keys(row):
    return {("sequence" if k.endswith(("seq", "seqs")) else k, row[k]) for k in GUARDS}


def cohort(rows):
    previous = select(rows, 80, 24)
    seen = set().union(*(keys(r) for r in rows if r["cif_file"] in previous))
    chosen = {}
    for row in sorted(rows, key=lambda r: hashlib.sha256(r["cif_file"].encode()).digest()):
        chains = {row["Hchain"], row["Lchain"], row["agchains"]}
        if (
            row["ab_ag_split"] == "test"
            and row["agtypes"] == "PROTEIN"
            and len(chains) == 3
            and all(chains)
            and "/" not in row["agchains"]
            and all(row[k] for k in GUARDS)
            and seen.isdisjoint(keys(row))
        ):
            chosen[row["cif_file"]] = row
            seen.update(keys(row))
    return chosen


def read_pair(stream, row):
    data = MMCIF2Dict(io.StringIO(stream.read().decode()))
    residues = geometry(data, row["Hchain"], row["Lchain"], row["agchains"], sasa=False)
    numbered = _number(residues, row)
    pair = []
    for role, key in [("heavy", "VH_numerable_seq"), ("light", "VL_numerable_seq")]:
        chain = [v for v in numbered if v["role"] == role]
        seq = "".join(v["aa"] for v in chain)
        if seq != row[key] or not set(seq) <= set("ACDEFGHIKLMNPQRSTVWY"):
            raise ValueError("incomplete or nonstandard chain")
        pair.append((seq, [v["contact_45"] for v in chain], [v["imgt"] for v in chain]))
    return pair


def historical_ap(fit, pairs):
    totals, positive = Counter(), Counter()
    for i, (_, labels, positions) in enumerate(fit):
        for y, p in zip(labels, positions, strict=True):
            if y is not None:
                totals[i % 2, p] += 1
                positive[i % 2, p] += int(y)
    prior = positive.total() / totals.total()
    values = []
    for pair in pairs:
        truth, scores = [], []
        for i, (_, labels, positions) in enumerate(pair):
            for y, p in zip(labels, positions, strict=True):
                if y is not None:
                    truth.append(int(y))
                    scores.append((positive[i, p] + 5 * prior) / (totals[i, p] + 5))
        if any(truth):
            values.append(average_precision_score(truth, scores))
    return values


def similarity(rows, previous, names):
    """Upper-bound normalized exact matches by the longest common subsequence."""
    aligner = PairwiseAligner(mode="global", match_score=1, mismatch_score=0, gap_score=0)
    indexed = {r["cif_file"]: r for r in rows}
    result = {}
    for key in ("VH_numerable_seq", "VL_numerable_seq", "agresolvedseqs"):
        ref = [indexed[name][key] for name in previous]
        result[key] = [
            max(aligner.score(seq, s) / max(len(seq), len(s)) for s in ref)
            for seq in (indexed[name][key] for name in names)
        ]
    return result


def main():
    if digest(ARCHIVE) != ARCHIVE_SHA:
        raise ValueError("archive digest mismatch")
    rows = metadata(ARCHIVE)
    chosen = cohort(rows)
    fit, dev, _, expected = load(Path(".local/esm-split.json.xz"))
    previous = select(rows, 80, 24)
    if hashlib.sha256("\n".join(previous).encode()).hexdigest() != expected:
        raise ValueError("pilot split mismatch")
    pairs, excluded = {}, Counter()
    with tarfile.open(ARCHIVE, "r|gz") as tf:
        for member in tf:
            key = Path(member.name).name
            if key in chosen:
                try:
                    pairs[key] = read_pair(tf.extractfile(member), chosen[key])
                except ValueError as exc:
                    excluded[str(exc)] += 1
    if len(pairs) + excluded.total() != len(chosen) or not pairs:
        raise ValueError("missing structures")
    held = [pairs[k] for k in chosen if k in pairs]
    scores = historical_ap(fit, held)
    reference = historical_ap(fit, [dev[i : i + 2] for i in range(0, len(dev), 2)])
    if not np.isclose(np.mean(reference), 0.6450424, atol=1e-6, rtol=0):
        raise ValueError("pilot reference changed")
    CACHE.write_bytes(lzma.compress(json.dumps(held).encode()))
    report = dict(
        selected=len(chosen),
        excluded=excluded,
        retained=len(held),
        evaluable=len(scores),
        macro_ap=float(np.mean(scores)),
        pilot_ap=float(np.mean(reference)),
        conditional_interval=np.quantile(
            np.random.default_rng(2718).choice(scores, (10000, len(scores))).mean(axis=1),
            [0.025, 0.975],
        ).tolist(),
        cache_sha256=digest(CACHE),
        files=[k for k in chosen if k in pairs],
    )
    similarities = similarity(rows, previous, report["files"])
    strict = np.max(list(similarities.values()), axis=0) < 0.90
    if len(scores) != len(held) or not strict.any():
        raise ValueError("Strict sensitivity cohort is unavailable")
    legacy = select_pairs(rows, 64, 24)
    legacy_keys = set().union(*(keys(row) for row in legacy.values()))
    by_name = {r["cif_file"]: r for r in rows}
    fresh = np.array([keys(by_name[n]).isdisjoint(legacy_keys) for n in report["files"]])
    if not fresh.any():
        raise ValueError("No legacy-disjoint cases")
    report.update(
        legacy_exact=len(set(legacy).intersection(report["files"])),
        fresh_indices=np.flatnonzero(fresh).tolist(),
        fresh_ap=float(np.mean(np.array(scores)[fresh])),
        max_similarity={k: max(v) for k, v in similarities.items()},
        strict_indices=np.flatnonzero(strict).tolist(),
        strict_ap=float(np.mean(np.array(scores)[strict])),
    )
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "held-out.json").write_text(json.dumps(report, indent=2, allow_nan=False))
    print({k: v for k, v in report.items() if k != "files"})


if __name__ == "__main__":
    main()
