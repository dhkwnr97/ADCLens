"""Exercise artifact creation, SQL checks and an optional loopback S3 round trip."""

import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path


def pipeline(out: Path):
    out.mkdir(exist_ok=True, parents=True)
    snakefile = Path(__file__).resolve().with_name("Snakefile")
    subprocess.run(
        [
            sys.executable,
            "-m",
            "snakemake",
            "--cores",
            "2",
            "--snakefile",
            str(snakefile),
            "--directory",
            str(out),
            "--rerun-incomplete",
            "--retries",
            "1",
        ],
        check=True,
        cwd=out,
    )
    result = out / "validated.json"
    metrics = json.loads(result.read_text())
    for file in ["dar.parquet", "potency.parquet"]:
        if hashlib.sha256((out / file).read_bytes()).hexdigest() != metrics[file]:
            raise ValueError("local checksum mismatch")
    if os.environ.get("ADCLENS_S3") == "loopback":
        import boto3
        from botocore.config import Config

        client = boto3.client(
            "s3",
            region_name="us-east-1",
            endpoint_url="http://127.0.0.1:18333",
            aws_access_key_id=os.environ["ADCLENS_KEY"],
            aws_secret_access_key=os.environ["ADCLENS_SECRET"],
            config=Config(s3={"addressing_style": "path"}, proxies={}),
        )
        hashes = {}
        for p in [out / "dar.parquet", out / "potency.parquet", result]:
            blob = p.read_bytes()
            sha = hashlib.sha256(blob).hexdigest()
            key = f"checks/{sha}/{p.name}"
            client.put_object(Bucket="adclens-demo", Key=key, Body=blob)
            restored = client.get_object(Bucket="adclens-demo", Key=key)["Body"].read()
            if hashlib.sha256(restored).hexdigest() != sha:
                raise ValueError("S3 round trip failed")
            hashes[p.name] = sha
        (out / "roundtrip.json").write_text(json.dumps(hashes, indent=2))
    return metrics


if __name__ == "__main__":
    print(json.dumps(pipeline(Path(sys.argv[1]).resolve())))
