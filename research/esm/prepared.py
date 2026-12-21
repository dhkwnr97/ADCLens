"""Portable, pinned subset of public SAbDab2 for this single experiment."""

import hashlib
import json
import lzma
from pathlib import Path

SHA = "96ee3f8dc99875e7acb8fe9d9380371a5be651302f84ddbd5fde80739ba1ae6e"


def _verify(data):
    if hashlib.sha256(data).hexdigest() != SHA:
        raise ValueError("unexpected prepared data digest")


def load(path):
    with lzma.open(path, "rb") as f:
        data = f.read(2_000_001)
    _verify(data)
    return json.loads(data)


def main():
    from .study import dataset

    data = json.dumps(dataset(), separators=(",", ":")).encode()
    _verify(data)
    path = Path(".local/esm-split.json.xz")
    path.parent.mkdir(exist_ok=True)
    path.write_bytes(lzma.compress(data, preset=6))
    print(f"Verified {path} with uncompressed SHA-256 {SHA}")


if __name__ == "__main__":
    main()
