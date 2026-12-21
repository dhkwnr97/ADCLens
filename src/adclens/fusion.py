"""Nested development-only fusion. No fitted artifact leaves the run."""

from itertools import combinations
from pathlib import Path

import numpy as np
from rapidfuzz.distance import Levenshtein
from scipy import sparse
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.preprocessing import normalize
from threadpoolctl import threadpool_limits

from .audit import equality, pilot
from .evaluation import controls, folds, groups, summarize
from .ingest import EXPECTED, read_adc, sequence
from .io import digest, save, table
from .payloadshift import FEATURES, describe, similarity

CONFIG = dict(
    endpoint="adcnet_label_10nM",
    source=EXPECTED,
    ab_min=0.8,
    chem_min=0.7,
    outer_bins=5,
    inner_bins=3,
    logistic_regularization="sklearn default L2, inverse strength 1",
    alpha=1.0,
    seed=1729,
    coverage=0.8,
    ab_representation="normalized chain-separated dipeptides",
    chemical_representation="role-separated chiral ECFP4 and scaled descriptors",
    calibration="none",
    scope="development_only",
)


def _dipeptides(s):
    alphabet = "ACDEFGHIKLMNPQRSTVWY"
    indices = [alphabet.index(c) for c in s]
    return np.bincount(
        [20 * i + j for i, j in zip(indices[:-1], indices[1:], strict=True)], minlength=400
    )


def _pairwise(values, score):
    keys = list(dict.fromkeys(values))
    index = {key: i for i, key in enumerate(keys)}
    sim = np.eye(len(keys))
    for i, j in combinations(range(len(keys)), 2):
        sim[i, j] = sim[j, i] = score(keys[i], keys[j])
    idx = [index[k] for k in values]
    return sim[np.ix_(idx, idx)]


def features(all_rows):
    good, bad, chains = [], [], []
    components = {}
    for r in all_rows:
        try:
            pair = tuple(sequence(s) for s in r.ab)
            for k in ("payload", "linker"):
                raw = getattr(r, k)
                components[k, raw] = describe(raw, k)
        except ValueError as e:
            bad.append(dict(record_id=r.record_id, source_row=r.source_row, reason=str(e)))
            continue
        good.append(r)
        chains.append(pair)
    if not good:
        raise ValueError("no complete pairs")

    def ab_sim(a, b):
        return min(Levenshtein.normalized_similarity(x, y) for x, y in zip(a, b, strict=True))

    chem = [r.chem for r in good]

    def chem_sim(a, b):
        return (
            sum(
                similarity(components[k, x], components[k, y])
                for k, x, y in zip(("payload", "linker"), a, b, strict=True)
            )
            / 2
        )

    ab = normalize(
        np.array([np.concatenate([_dipeptides(s) for s in pair]) for pair in chains], dtype=float)
    )
    # Fixed unit scales, independent of the observed cohort.
    scales = np.array([1000, 200, 10, 20, 5, 10, 20])
    blocks = []
    for k in ("payload", "linker"):
        mols = [components[k, getattr(r, k)] for r in good]
        bits = np.zeros((len(good), 2048))
        for i, m in enumerate(mols):
            bits[i, list(m["bits"])] = 1
        desc = np.array([[m[s] for s in FEATURES] for m in mols]) / scales
        blocks.extend([normalize(bits), desc])
    data = dict(
        ab=sparse.csr_matrix(ab),
        chem=sparse.csr_matrix(np.hstack(blocks)),
        ab_sim=_pairwise(chains, ab_sim),
        chem_sim=_pairwise(chem, chem_sim),
        dar=np.array([r.dar_raw for r in good]),
    )
    return good, bad, data, list(components.values())


def _fit(x, y, tr, te):
    if len(np.unique(y[tr])) < 2:
        return np.full(len(te), y[tr].mean())
    model = LogisticRegression(max_iter=500, tol=1e-7)
    model.fit(x[tr], y[tr])
    return model.predict_proba(x[te])[:, 1]


def _base(d, y, tr, te):
    same = d["dar"][te, None] == d["dar"][tr]
    dar = (same @ y[tr] + 2 * y[tr].mean()) / (same.sum(1) + 2)
    return np.column_stack([dar, *[_fit(d[k], y, tr, te) for k in ("ab", "chem")]])


def _risk_features(d, base, tr, te):
    distances = [1 - d[k][np.ix_(te, tr)].max(1) for k in ("ab_sim", "chem_sim")]
    return np.column_stack([*distances, base.std(1), 0.5 - abs(base.mean(1) - 0.5)])


def predict_fold(d, y, train, test, a, b):
    """Use inner OOF base predictions for stacking and proxy residual ranking."""
    meta = np.full((len(y), 3), np.nan)
    support = np.full((len(y), 4), np.nan)
    for tr, te in folds(train, a, b, CONFIG["inner_bins"]):
        meta[te] = _base(d, y, tr, te)
        support[te] = _risk_features(d, meta[te], tr, te)
    meta[test] = _base(d, y, train, test)
    support[test] = _risk_features(d, meta[test], train, test)
    fused = _fit(meta, y, train, test)
    mean = meta.mean(1)
    risk = Ridge(alpha=CONFIG["alpha"]).fit(support[train], (mean[train] - y[train]) ** 2)
    return dict(
        prevalence=np.full(len(test), y[train].mean()),
        dar=meta[test, 0],
        ab=meta[test, 1],
        chem=meta[test, 2],
        mean=mean[test],
        fusion=fused,
        ab_distance=support[test, 0],
        chem_distance=support[test, 1],
        uncertainty=0.5 - abs(fused - 0.5),
        combined=risk.predict(support[test]),
    )


def benchmark(book: Path, out: Path):
    rows = read_adc(book)
    exact = pilot(rows)
    if exact["keys"] != {"distinct": 415, "repeated": 19, "mixed": 2}:
        raise ValueError("pinned duplicate gate failed")
    save(out / "pilot.json", exact)
    table(out / "records.parquet", [r.export() for r in rows])
    good, bad, d, mols = features(rows)
    if bad:
        table(out / "rejected.tsv", bad)
    table(out / "chemical_evidence.parquet", mols)
    ids = np.array([r.record_id for r in good])
    antigens = [r.antigen for r in good]
    ag = groups(equality(antigens), 1)
    a = groups(d["ab_sim"], CONFIG["ab_min"])
    b = groups(d["chem_sim"], CONFIG["chem_min"])
    components = groups(np.equal.outer(a, a) | np.equal.outer(b, b), 1)
    index = np.arange(len(good))
    plans = {
        "exact": (
            groups(equality([r.ab for r in good]), 1),
            groups(equality([r.chem for r in good]), 1),
        ),
        "clustered": (a, b),
    }
    # Count strict component-level scaffold overlap separately from combination novelty.
    scaffolds = [
        equality([describe(getattr(r, k), k)["scaffold"] or "ACYCLIC" for r in good])
        for k in ("payload", "linker")
    ]
    strict = (~(scaffolds[0] | scaffolds[1] | np.equal.outer(a, a))).sum(axis=1)
    diagnostics = {}
    for key, thresholds in [("ab_sim", [0.7, 0.8, 0.9]), ("chem_sim", [0.5, 0.7, 0.85])]:
        diagnostics[key] = {}
        for t in thresholds:
            sizes = np.bincount(groups(d[key], t))
            diagnostics[key][str(t)] = dict(groups=len(sizes), largest=int(max(sizes)))
    lock = {"config": CONFIG, "groups": {}, "folds": {}}
    all_folds = {}
    for name, (left, right) in plans.items():
        splits = list(folds(index, left, right, CONFIG["outer_bins"]))
        if not np.array_equal(np.sort(np.concatenate([te for _, te in splits])), index):
            raise ValueError("test partition is incomplete")
        lock["groups"][name] = {
            r.record_id: [int(left[i]), int(right[i])] for i, r in enumerate(good)
        }
        lock["folds"][name] = [
            dict(train=ids[tr].tolist(), test=ids[te].tolist()) for tr, te in splits
        ]
        all_folds[name] = splits
    save(out / "splits.json", lock)
    y = np.array([r.label for r in good])
    results = []
    metrics = dict(
        scope="development_only",
        endpoint=CONFIG["endpoint"],
        rows=len(rows),
        eligible=len(good),
        excluded=len(bad),
        split_sha256=digest(out / "splits.json"),
        cluster_counts=[len(set(a)), len(set(b))],
        sensitivity=diagnostics,
        component_scaffold_train_range=[int(strict.min()), int(strict.max())],
        connected_sizes=sorted(np.bincount(components).tolist(), reverse=True),
        external_validation=None,
        interval=None,
    )
    with threadpool_limits(limits=1):
        for name, (left, right) in plans.items():
            predictions = []
            for fold, (tr, te) in enumerate(all_folds[name]):
                scores = predict_fold(d, y, tr, te, left, right)
                predictions.extend(
                    dict(
                        split=name,
                        fold=fold,
                        record_id=good[i].record_id,
                        train_n=len(tr),
                        antigen_group=str(ag[i]),
                        component=int(components[i]),
                        label=int(y[i]),
                        **{k: float(v[j]) for k, v in scores.items()},
                    )
                    for j, i in enumerate(te)
                )
            results.extend(predictions)
            metrics[name] = summarize(predictions)
            metrics[name]["controls"] = controls(y, d["dar"], all_folds[name], ag, CONFIG["seed"])
            metrics[name]["training_range"] = [
                int(f(r["train_n"] for r in predictions)) for f in (min, max)
            ]
    table(out / "oof.parquet", results)
    save(out / "metrics.json", metrics)
    return metrics
