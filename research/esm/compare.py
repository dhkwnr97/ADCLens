"""Check matched experimental conditions before comparing distributed pilot outputs."""

import argparse
import json
import math
from pathlib import Path

SETTINGS = (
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
EXPECTED = {(seed, arm) for seed in (17, 29, 43) for arm in ("frozen", "last_block")}


def _runs(report):
    indexed = {}
    for run in report["runs"]:
        key = run["seed"], run["arm"]
        if key in indexed or run["macro_pairs"] != 24:
            raise ValueError("duplicate fit or incomplete development subset")
        if not all(0 <= run[m] <= 1 for m in ("macro_ap", "pooled_ap")):
            raise ValueError("invalid average precision")
        norm = run["last_block_delta_l2"]
        if not math.isfinite(norm) or norm < 0 or (norm > 0) != (key[1] == "last_block"):
            raise ValueError("unexpected final block update")
        indexed[key] = run
    if set(indexed) != EXPECTED:
        raise ValueError("expected both arms for three seeds")
    return indexed


def compare(one, two):
    if (one["world_size"], two["world_size"]) != (1, 2):
        raise ValueError("expected one worker and two workers in that order")
    for key in SETTINGS:
        if one[key] != two[key]:
            raise ValueError(f"incompatible {key}")
    left, right = map(_runs, (one, two))
    return {
        "rank_zero_devices": [d["device_rank0"] for d in (one, two)],
        "matched_fits": len(left),
        "split_sha256": one["split_sha256"],
        **{
            f"max_abs_{metric}_delta": max(abs(left[k][metric] - right[k][metric]) for k in left)
            for metric in ("macro_ap", "pooled_ap", "last_block_delta_l2")
        },
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("one", type=Path)
    p.add_argument("two", type=Path)
    args = p.parse_args()
    print(
        json.dumps(
            compare(*(json.loads(f.read_text()) for f in (args.one, args.two))),
            indent=2,
            allow_nan=False,
        )
    )
