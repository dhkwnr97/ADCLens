"""Blind two-axis splits and descriptive selective performance diagnostics."""

import numpy as np
from scipy.sparse.csgraph import connected_components
from sklearn.metrics import average_precision_score


def groups(matrix, threshold):
    """Transitive closure. No class labels enter group construction."""
    return connected_components(matrix >= threshold, directed=False)[1]


def _bins(ids, k):
    values, counts = np.unique(ids, return_counts=True)
    load = np.zeros(k, dtype=int)
    assignment = {}
    for j in np.argsort(-counts, kind="stable"):
        slot = int(load.argmin())
        assignment[values[j]] = slot
        load[slot] += counts[j]
    return np.array([assignment[g] for g in ids])


def check_split(train, test, a, b):
    if any(np.intersect1d(g[train], g[test]).size for g in (a, b)):
        raise ValueError("group leakage")
    if not len(train) or not len(test):
        raise ValueError("empty split")


def folds(index, a, b, k):
    """Test a grid cell. Purge the corresponding whole row and column of bins."""
    left, right = _bins(a[index], k), _bins(b[index], k)
    for i, j in sorted(set(zip(left, right, strict=True))):
        test = index[(left == i) & (right == j)]
        train = index[(left != i) & (right != j)]
        check_split(train, test, a, b)
        yield train, test


def risk_curve(y, p, policies, ids):
    loss = (p - y) ** 2
    result = {}
    if len(set(ids)) != len(y) or len(y) == 0:
        raise ValueError("expected unique evaluation IDs")
    orders = {name: np.lexsort((ids, scores)) for name, scores in policies.items()}
    for percent in range(50, 101, 5):
        n = max(1, len(y) * percent // 100)
        result[f"{percent / 100:.2f}"] = {
            "n": n,
            **{name: float(loss[order[:n]].mean()) for name, order in orders.items()},
        }
    return result


def metrics(y, p):
    bins = []
    for j in range(10):
        keep = np.minimum((10 * p).astype(int), 9) == j
        if keep.any():
            bins.append(
                dict(
                    bin=j, n=int(keep.sum()), mean=float(p[keep].mean()), rate=float(y[keep].mean())
                )
            )
    return dict(
        brier=float(np.mean((p - y) ** 2)),
        average_precision=float(average_precision_score(y, p)) if len(set(y)) == 2 else None,
        reliability=bins,
    )


def summarize(rows):
    y = np.array([r["label"] for r in rows])
    ids = np.array([r["record_id"] for r in rows])
    cols = {
        k: np.array([r[k] for r in rows])
        for k in ("prevalence", "dar", "ab", "chem", "mean", "fusion")
    }
    policies = {
        k: np.array([r[k] for r in rows])
        for k in ("uncertainty", "ab_distance", "chem_distance", "combined")
    }
    curve = risk_curve(y, cols["fusion"], policies, ids)
    at80 = curve["0.80"]
    simple = min(at80[k] for k in policies if k != "combined")
    antigen = {}
    for key in sorted({r["antigen_group"] for r in rows}):
        keep = np.array([r["antigen_group"] == key for r in rows])
        antigen[key] = {
            "n": int(keep.sum()),
            "brier": float(((y[keep] - cols["fusion"][keep]) ** 2).mean()),
        }
    return dict(
        n=len(y),
        models={k: metrics(y, p) for k, p in cols.items()},
        risk=curve,
        best_simple_minus_combined_80=simple - at80["combined"],
        by_antigen=antigen,
    )


def controls(y, dar, splits, antigen, seed):
    """Matched-size row sampling and a training-only within-antigen perturbation."""

    def score(train, test, labels):
        m = dar[test, None] == dar[train]
        p = (m @ labels + 2 * labels.mean()) / (m.sum(1) + 2)
        return float(((p - y[test]) ** 2).sum())

    rng = np.random.default_rng(seed)
    random = []
    changed = set()
    shuffled = 0.0
    for tr, te in splits:
        labels = y[tr].copy()
        for g in np.unique(antigen[tr]):
            keep = antigen[tr] == g
            labels[keep] = rng.permutation(labels[keep])
        changed.update(tr[labels != y[tr]])
        shuffled += score(tr, te, labels)
    for _ in range(10):
        loss = 0.0
        for tr, te in splits:
            pool = np.setdiff1d(np.arange(len(y)), te)
            sample = rng.choice(pool, size=len(tr), replace=False)
            loss += score(sample, te, y[sample])
        random.append(loss / len(y))
    return dict(
        random_size_matched_dar_brier=random,
        permuted_rows=len(changed),
        within_group_permuted_dar_brier=shuffled / len(y) if changed else None,
    )
