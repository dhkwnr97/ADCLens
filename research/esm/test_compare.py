import copy
import unittest

from research.esm.compare import compare


class EvidenceTests(unittest.TestCase):
    def setUp(self):
        self.one = {
            key: "same"
            for key in (
                "archive_sha256",
                "split_sha256",
                "checkpoint",
                "files",
                "global_batch",
                "epochs",
                "head_lr",
                "block_lr",
                "fit",
                "dev",
                "position_control",
            )
        }
        self.one.update(
            device_rank0="cuda",
            world_size=1,
            runs=[
                dict(
                    seed=seed,
                    arm=arm,
                    macro_ap=0.42,
                    pooled_ap=0.41,
                    macro_pairs=24,
                    last_block_delta_l2=float(arm == "last_block"),
                )
                for seed in (17, 29, 43)
                for arm in ("frozen", "last_block")
            ],
        )
        self.two = copy.deepcopy(self.one)
        self.two["world_size"] = 2

    def test_reordered_pairs_are_joined_by_seed(self):
        self.two["runs"][0]["pooled_ap"] += 0.01
        self.two["runs"].reverse()
        self.assertAlmostEqual(compare(self.one, self.two)["max_abs_pooled_ap_delta"], 0.01)

    def test_no_duplicate_fit_or_mismatched_data(self):
        for name, bad in [
            ("runs", self.two["runs"][:-1]),
            ("runs", self.two["runs"] * 2),
            ("fit", "different"),
            ("world_size", 1),
        ]:
            with self.assertRaises(ValueError):
                compare(self.one, dict(self.two, **{name: bad}))

    def test_check_complete_evaluation_and_finite_results(self):
        for key, value in (
            ("macro_pairs", 23),
            ("macro_ap", float("nan")),
            ("last_block_delta_l2", 2),
        ):
            bad = copy.deepcopy(self.two)
            bad["runs"][0][key] = value
            with self.assertRaises(ValueError):
                compare(self.one, bad)

    def test_prepared_data_rejects_an_unreviewed_source(self):
        import lzma
        import tempfile
        from pathlib import Path

        from research.esm.prepared import load

        with tempfile.TemporaryDirectory() as temp:
            p = Path(temp) / "split.xz"
            p.write_bytes(lzma.compress(b"[]"))
            with self.assertRaisesRegex(ValueError, "digest"):
                load(p)
