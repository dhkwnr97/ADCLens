"""One retrospective 7OJH blind-site control using the upstream DiffDock-L defaults."""

import hashlib
import json
import os
import random
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import numpy as np
import torch
from rdkit import Chem

ROOT = Path(__file__).resolve().parents[3]
SOURCE = Path.home() / ".cache/adclens/diffdock/src"
INPUT = ROOT / "reports/cadd/control2"
REVISION = "85c49b60d3e0b0182a59ee43a34a6d7036981284"
SEED = int(os.environ.get("ADCLENS_SEED", "1729"))
OUTPUT = ROOT / "reports/cadd" / ("diffdock" if SEED == 1729 else f"diffdock-{SEED}")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def evaluate(directory):
    sys.path.insert(0, str(ROOT / "research/cadd"))
    from redock import score

    confidence = []
    merged = directory / "poses.sdf"
    with Chem.SDWriter(str(merged)) as writer:
        for rank in range(1, 11):
            (file,) = directory.glob(f"rank{rank}_confidence*.sdf")
            value = float(file.stem.split("_confidence")[1])
            if not np.isfinite(value) or (confidence and value > confidence[-1]):
                raise ValueError("Invalid confidence or rank order")
            confidence.append(value)
            (pose,) = Chem.SDMolSupplier(str(file))
            if pose is None or pose.GetNumHeavyAtoms() != 31:
                raise ValueError(f"Invalid pose at rank {rank}")
            pose.SetIntProp("rank", rank)
            pose.SetDoubleProp("confidence_rounded", value)
            writer.write(pose)
    reference = Chem.SDMolSupplier(str(INPUT / "observed.sdf"))[0]
    result = score(str(merged), reference)
    result["confidence_rounded"] = confidence
    result["best_rank"] = result["rmsd_A"].index(result["best_A"]) + 1
    return merged, result


def main():
    os.chdir(SOURCE)
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    if revision != REVISION:
        raise RuntimeError("Unexpected DiffDock revision")
    subprocess.run(["git", "diff", "--exit-code", "HEAD", "--", "*.py", "*.yaml"], check=True)
    sys.path.insert(0, str(SOURCE))
    random.seed(SEED)
    np.random.seed(SEED)
    torch.manual_seed(SEED)
    import inference
    from utils.inference_utils import get_sequences_from_pdbfile

    receptor = str(INPUT / "protein.pdb")
    chains = get_sequences_from_pdbfile(receptor).split(":")
    if list(map(len, chains)) != [569, 569]:
        raise ValueError("Expected two 569-residue protomers")
    with tempfile.TemporaryDirectory(dir=SOURCE.parent) as temp:
        args = inference.get_parser().parse_args(
            [
                "--complex_name",
                "7OJH",
                "--protein_path",
                receptor,
                "--ligand_description",
                str(INPUT / "independent-start.sdf"),
                "--batch_size",
                "2",
                "--out_dir",
                temp,
            ]
        )
        start = time.perf_counter()
        inference.main(args)
        torch.cuda.synchronize()
        duration = time.perf_counter() - start
        merged, result = evaluate(Path(temp) / "7OJH")
        result.update(
            revision=revision,
            seed=SEED,
            batch_size=args.batch_size,
            chain_lengths=list(map(len, chains)),
            gpu=torch.cuda.get_device_name(),
            inference_seconds=duration,
            peak_allocated_bytes=torch.cuda.max_memory_allocated(),
            sha256={
                p.name: digest(p)
                for p in [
                    INPUT / "protein.pdb",
                    INPUT / "independent-start.sdf",
                    INPUT / "observed.sdf",
                    SOURCE / "default_inference_args.yaml",
                    *sorted(SOURCE.glob("workdir/v1.1/*/*.pt")),
                    merged,
                ]
            },
        )
        OUTPUT.mkdir(parents=True, exist_ok=True)
        (OUTPUT / "poses.sdf").write_bytes(merged.read_bytes())
        (OUTPUT / "pose.json").write_text(json.dumps(result, indent=2) + "\n")
        print(json.dumps(result))


if __name__ == "__main__":
    main()
