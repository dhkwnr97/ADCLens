import numpy as np

from adclens.evaluation import controls


def test_controls_preserve_test_isolation_and_sample_size():
    y = np.array([1, 1, 0, 0, 1, 0])
    dar = np.array(["A", "B", "A", "B", "A", "B"])
    folds = [(np.array([0, 1]), np.array([2, 3])), (np.array([2, 3]), np.array([0, 1, 4, 5]))]
    r = controls(y, dar, folds, np.arange(6), 42)
    assert r["permuted_rows"] == 0
    assert r["within_group_permuted_dar_brier"] is None
    assert len(r["random_size_matched_dar_brier"]) == 10
    assert r == controls(y, dar, folds, np.arange(6), 42)
