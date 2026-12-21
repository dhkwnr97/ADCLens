import numpy as np
import pytest

from .holdout import cohort, historical_ap, similarity
from .sequence_qc import alignment_baseline, evaluate
from .test_pilot import row


def test_cohort_excludes_each_family_and_prior_sequence():
    rows = [row(i) for i in range(104)]
    test = [dict(row(104 + i), ab_ag_split="test") for i in range(4)]
    test[0]["ab_cluster"] = rows[0]["ab_cluster"]
    test[1]["agclusters"] = rows[1]["agclusters"]
    test[2]["VH_numerable_seq"] = rows[1]["VL_numerable_seq"]
    assert list(cohort(rows + test)) == [test[3]["cif_file"]]
    assert cohort(rows + test) == cohort(test + rows[::-1])


def test_similarity_counts_insertions():
    rows = [dict(row(i), VH_numerable_seq=s) for i, s in enumerate(("ACT", "ACGT"))]
    assert similarity(rows, ["cif_file_0"], ["cif_file_1"])["VH_numerable_seq"] == [0.75]


def test_ap_ignores_mask_and_preserves_ties():
    pair = [("AC", [1, 0], ["1", "2"]), ("D", [None], ["1"])]
    assert historical_ap(pair, [pair]) == [1]
    test = [("AC", [1, 0], ["3", "4"]), pair[1]]
    assert historical_ap(pair, [test]) == [0.5]


def test_role_specific_qc_excludes_contact_labels():
    pair = [("AC", [None, None], ["1", "2"]), ("DG", [None, None], ["1", "2"])]
    features = [np.eye(4)[:2], np.eye(4)[2:]]
    accuracy, exact = evaluate(pair, pair, features * 2)
    assert accuracy == 1
    np.testing.assert_equal(exact, [1, 1])
    changed = [("ATC", [None] * 3, ["1", "1A", "2"]), pair[1]]
    assert alignment_baseline(pair, changed)[0] == pytest.approx((2 / 3 + 1) / 2)
