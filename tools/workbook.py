"""Generate a workbook report locally without opening a network socket."""

import argparse
import io
from pathlib import Path

from adclens.lab import create_app


def report(kind, source, target):
    with source.open("rb") as f:
        data = f.read(4_000_001)
    if len(data) > 4_000_000:
        raise ValueError("Workbook exceeds 4 MB.")
    with create_app().test_client() as client:
        response = client.post(
            f"/review/{kind}", data={"file": (io.BytesIO(data), "measurements.xlsx")}
        )
        if response.status_code != 200:
            raise ValueError("Check the template and units in the ADCLens laboratory.")
        archive = client.get(response.headers["X-Report"])
        if archive.status_code != 200 or not archive.data.startswith(b"PK"):
            raise ValueError("Report generation failed.")
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("xb") as out:
            out.write(archive.data)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("kind", choices=["potency", "dar"])
    parser.add_argument("source", type=Path)
    parser.add_argument("target", type=Path)
    args = parser.parse_args()
    report(args.kind, args.source, args.target)
    print(args.target)
