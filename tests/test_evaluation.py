import numpy as np
import pytest

from adclens.evaluation import check_split, folds, groups, risk_curve
from adclens.fusion import predict_fold


def test_transitive_groups_and_union():
    matrix = np.array([[1, 0.9, 0.1], [0.9, 1, 0.9], [0.1, 0.9, 1]])
    assert len(set(groups(matrix, 0.8))) == 1
    a = np.array([0, 0, 1, 1, 2, 2, 3, 3])
    b = np.array([3, 4, 4, 2, 5, 2, 1, 5])
    pairs = list(folds(np.arange(8), a, b, 3))
    assert sorted(i for _, te in pairs for i in te) == list(range(8))
    for tr, te in pairs:
        assert not set(a[te]) & set(a[tr])
        assert not set(b[te]) & set(b[tr])
    with pytest.raises(ValueError, match="leakage"):
        check_split(np.array([1, 2]), np.array([0]), a, b)


def test_risk_uses_same_count_without_labels():
    y = np.array([0, 0, 0, 0, 1])
    p = np.array([0.0, 0.0, 0.0, 0.0, 0.0])
    policies = {"bad": np.array([1, 2, 3, 4, 0]), "tied": np.zeros(5)}
    r = risk_curve(y, p, policies, np.array(list("abcde")))
    assert r["0.80"] == {"n": 4, "bad": 0.25, "tied": 0}


def test_outer_labels_cannot_change_fitted_scores():
    a, b = np.indices((6, 6)).reshape(2, -1)
    y = (a + b) % 2
    train, test = next(folds(np.arange(len(y)), a, b, 3))
    data = dict(
        ab=np.eye(6)[a],
        chem=np.eye(6)[b],
        dar=a.astype(str),
        ab_sim=np.equal.outer(a, a) * 1.0,
        chem_sim=np.equal.outer(b, b) * 1.0,
    )
    p = predict_fold(data, y, train, test, a, b)
    y[test] = 1 - y[test]
    q = predict_fold(data, y, train, test, a, b)
    for k in p:
        np.testing.assert_allclose(p[k], q[k])


def test_exact_arithmetic_controls():
    from adclens.evaluation import metrics
    from adclens.fusion import _base

    assert metrics(np.array([0.0, 1.0]), np.array([0.25, 0.5]))["brier"] == 0.15625
    y = np.array([1.0, 0.0, 1.0, 1.0, 0.0, 0.0])
    d = dict(dar=np.array(list("aabbca")), ab=np.eye(6), chem=np.eye(6))
    pred = _base(d, y, np.arange(5), np.array([5]))
    assert pred[0, 0] == pytest.approx(0.55)
    assert risk_curve(np.ones(414), np.zeros(414), {}, np.arange(414))["0.80"]["n"] == 331
