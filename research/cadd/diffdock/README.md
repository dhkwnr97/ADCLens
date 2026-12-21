# DiffDock-L on the 7OJH homodimer

This single retrospective control asks whether blind placement recovers the deposited topotecan pose. The [upstream code](https://github.com/gcorso/DiffDock/tree/85c49b60d3e0b0182a59ee43a34a6d7036981284) reads the ligand graph from `independent-start.sdf`, discards its coordinates and generates a conformer. It receives both protomers from the ligand-stripped structure without a pocket or grid. The observed ligand enters only after inference.

The default configuration draws ten samples with 19 executed diffusion steps. Batch size is two. The script sets the Python, NumPy and PyTorch seeds to 1729. RDKit conformer generation follows upstream defaults and CUDA operations may vary across runs. The output keeps upstream numeric ranks, including any ties in the rounded confidence values. Confidence does not measure binding affinity.

## Reproduction

Use Linux x86-64 and a CUDA-capable GPU. Start in the repository root with the completed [redocking control](../README.md) in `reports/cadd/control2`. This separate environment needs Python 3.10 with headers, a C/C++ compiler, Git, curl and uv. The tested WSL environment used Python 3.10.12, uv 0.14.0 and ProDy 2.4.1. No folding model is required for a supplied PDB.

```bash
set -e
project="$PWD"
work="$HOME/.cache/adclens/diffdock"
mkdir -p "$work"
cd "$work"
export XDG_CACHE_HOME="$work/cache" UV_CACHE_DIR="$work/uv-cache" TORCH_HOME="$work/torch"
git clone https://github.com/gcorso/DiffDock.git src
git -C src checkout 85c49b60d3e0b0182a59ee43a34a6d7036981284
uv venv --python 3.10
uv pip install numpy==1.23.5 setuptools==69.5.1 wheel==0.48.0
uv pip install --no-build-isolation-package prody \
  --find-links https://data.pyg.org/whl/torch-1.13.0+cu117.html \
  -r "$project/research/cadd/diffdock/requirements.txt"
curl -fsSL https://github.com/gcorso/DiffDock/releases/download/v1.1/diffdock_models.zip -o models.zip
echo '5a95b6a1555be47ab1d6f0a8ffd25152f7fe32f5956005bb821e13e7a37d4a3d  models.zip' | sha256sum -c -
.venv/bin/python -m zipfile -e models.zip src/workdir/v1.1
export OMP_NUM_THREADS=3 OPENBLAS_NUM_THREADS=3 PYTHONHASHSEED=1729
.venv/bin/python -Bu "$project/research/cadd/diffdock/run.py"
```

For subsequent runs skip cloning, installation and extraction. The first run needs the ESM2 t33 650M UR50D checkpoint and its contact regression file in `$TORCH_HOME/hub/checkpoints` or network access for the automatic download. DiffDock builds rotation and torsion lookup arrays in the source checkout. The local pilot parallelized independent SO(3) epsilon values and rows of the torus gradient using the same upstream functions and array dimensions. The commands above allow the unmodified serial cache initialization.

The script replaces `reports/cadd/diffdock/poses.sdf` and `pose.json` after checking all ten poses via [redock.score](../redock.py). The comparison uses 31 heavy atoms in the receptor frame without fitting the ligand. The prespecified criterion is rank 1 below 2 Å. The minimum across ranks is diagnostic. The inference timer excludes imports, lookup table initialization and evaluation. GPU memory refers to peak PyTorch allocation in this process.

Repeat with `ADCLENS_SEED=1730 .venv/bin/python -Bu "$project/research/cadd/diffdock/run.py"` for the second run in `reports/cadd/diffdock-1730`. Save standard output and standard error for each run. Both returned ten poses. Upstream sampling reported failures for one of two samples at batch 3 steps 2 and 7 (1729), and batch 1 step 5 and batch 2 steps 13 and 18 (1730). The sampler replaces nonfinite values. We cannot assign those warnings to final ranks. Treat both runs as numerically flagged. See the [orientation audit](../../../docs/DOCKING.md#orientation-sensitivity).
