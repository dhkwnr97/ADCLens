import unittest

import numpy as np
from orientations import density_score, exchange, matched


class OrientationTests(unittest.TestCase):
    def test_exchange_preserves_chirality(self):
        x = np.random.default_rng(6).normal(size=(35, 3))
        y = x @ np.diag([-1.0, -1.0, 1.0]) + [10.0, 3.0, 0.0]
        tr, error = exchange(x, y)
        np.testing.assert_allclose(tr(x), y, atol=1e-9)
        np.testing.assert_allclose(tr(y), x, atol=1e-9)
        self.assertLess(error, 1e-9)
        with self.assertRaises(ValueError):
            exchange(x, y[:3])

    def test_constant_map_is_not_scored(self):
        pts = np.eye(3)
        with self.assertRaises(ValueError):
            density_score(pts, np.ones(3), np.array([[0, 0, 0]]), np.array([6]))
        self.assertAlmostEqual(
            density_score(pts, np.array([1.0, 0.0, 0.0]), pts[:1], np.array([6])), 1.0
        )

    def test_match_by_residue(self):
        a, b = matched({2: [1, 0, 0], 1: [0, 0, 1]}, {1: [0, 0, 4], 3: [0, 0, 0], 2: [1, 0, 1]})
        np.testing.assert_array_equal(a, [[0, 0, 1], [1, 0, 0]])
        np.testing.assert_array_equal(b, [[0, 0, 4], [1, 0, 1]])
