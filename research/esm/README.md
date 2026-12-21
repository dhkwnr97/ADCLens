# ESM-2 pilot for antibody contact identification

The IMGT position control ranked contacts best on this internal development split. Updating the final transformer block improved discrimination over frozen features. The sample is small and does not support a deployment decision.

## Observations

One NVIDIA GeForce RTX 2070 SUPER ran both arms with CUDA 12.8, PyTorch 2.9.1+cu128, Transformers 4.57.6 and Python 3.13.18. Each arm used the same three seeds and six epochs. A replay returned identical average precision (AP) values and final-block parameter changes for all six fits.

| Model | Trainable parameters | Pooled AP | Mean per-complex AP |
| --- | ---: | ---: | ---: |
| Chain and IMGT position frequencies | Empirical | 0.5822 | 0.6450 |
| Frozen ESM-2 and linear head | 321 | 0.5013 | 0.5299 |
| Final ESM-2 block and linear head | 1,233,281 | 0.5644 | 0.5879 |

Model scores above average the seed-specific metrics. Pooled AP ranks all evaluable residues together. Macro AP first scores each complex across both chains and then weights complexes equally. All 24 development complexes had positives. The final-block L2 change was zero for frozen runs and 1.348–1.383 for partial fine-tuning. Peak PyTorch allocations were 150.4 and 216.8 MiB respectively. These exclude memory outside the allocator.

The mean paired macro AP difference was +0.0580 against frozen features and −0.0571 against the position control. Descriptive 95% percentile bootstrap intervals were [0.0392, 0.0768] and [−0.0924, −0.0232]. We averaged the seeds within each complex and resampled the 24 complex-level differences 10,000 times with seed 2718. This quantifies sensitivity to development composition conditional on the fitted models. It excludes training-set and split variation.

## Data and scope

Capel, Vavourakis, Williams, Taylor and Deane released the [SAbDab2 Machine Learning Dataset v0.3.0](https://doi.org/10.5281/zenodo.23343734) under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The [record metadata](https://zenodo.org/api/records/23343734) lists MD5 `75662fe08cb542177971fa3ded2cd800`, verified locally. The reader also checks the project's SHA-256 pin. This analysis selects a subset and derives contact labels.

1. Read split metadata to check the official train/test cluster boundary. Select only training complexes with heavy and light chains and one protein antigen. No official test coordinates entered the original pilot. The separate assessment below uses public test structures.
2. Sort by SHA-256 of the coordinate filename. Greedily retain distinct PDB IDs, antibody clusters, antigen clusters, joint clusters, chain IDs and exact numbered antibody or resolved antigen sequences. Assign the first 80 to fitting and the next 24 to development. This selection favors cluster diversity over population representativeness.
3. Match both observed numbered sequences exactly using the project's IMGT adapter. All 104 selected complexes passed. The endpoint is an observed antibody–antigen heavy-atom distance of at most 4.5 Å in model 1. Exclude ambiguous negatives with incomplete antibody atoms. Restrict scoring to mapped residues. Missing antigen atoms may still hide contacts.
4. Fit on 18,274 labeled residues including 1,534 positives, excluding 74 masked residues. Evaluate on 5,404 labeled residues including 497 positives (9.20%), excluding 83 masked residues. Also exclude start, end and padding tokens from loss and metrics.

The [ESM-2 8M checkpoint](https://huggingface.co/biohub/esm2_t6_8M_UR50D) is labeled MIT. See the [upstream license](https://github.com/Biohub/esm-archive/blob/main/LICENSE). The script pins a revision and checks SHA-256 for the safetensors file, vocabulary and configuration. It discards the masked-language-model head and trains a linear classifier over the 320-dimensional output of the six-block encoder. Encode heavy and light chains separately without antigen sequence, geometry or numbering features. The separate position control uses chain role and IMGT position with five pseudo-observations at the training contact rate.

Both neural arms use AdamW with weight decay 0.01, a head learning rate of 0.005 and 16 chains per global batch. The partial arm updates the sixth block at 0.00005. Seeds 17, 29 and 43 control initialization and epoch ordering. Weighted binary cross-entropy uses the training negative-to-positive ratio as the positive weight. Scores are uncalibrated rankings. There is no early stopping or hyperparameter search. Similar sequence families and overlap with pretraining data remain possible. This task does not estimate binding affinity, ADC efficacy or conjugation suitability.

## Reproduce from the repository root

Place the original archive at `data/raw/SAbDab2_v0.3.0/splits.tar.gz`. Use a separate research environment. The first download needs network access. Subsequent runs load only local files. These PowerShell commands target the tested Windows GPU setup.

```powershell
$env:UV_CACHE_DIR = ".local/esm-cache"
$env:HF_HOME = ".local/esm-hf"
$env:PYTHONPATH = "src"
$env:CUBLAS_WORKSPACE_CONFIG = ":4096:8"
$env:OMP_NUM_THREADS = "2"
uv venv .local/esm-venv --python 3.13
$py = ".local/esm-venv/Scripts/python.exe"
uv pip install --python $py --torch-backend=cu128 torch==2.9.1 transformers==4.57.6 biopython==1.89 scikit-learn==1.10.0 numpy==2.5.5 scipy==1.18.1 pyarrow==26.0.1 pytest==9.2.0
& $py -m pytest research/esm -q
& $py -m research.esm.pilot --fetch-only
& $py -m research.esm.pilot
```

The original 17 synthetic tests use random tiny models and require no trained checkpoint or archive. The pilot writes aggregate JSON to `reports/esm/cuda-1.json` and keeps weights in `.local/esm-weights`. No training examples, coordinates, predictions or fine-tuned weights are saved. Re-running replaces the aggregate report for the same device type and world size.

## Distributed path

Each worker reads the same checked archive. A deterministic common batch is partitioned into disjoint shards. The loss uses the all-reduced valid token count and compensates for gradient averaging. World size must divide both global batch size and training chain count. Each worker evaluates all development examples and only rank zero writes results.

The native Windows build failed at TCP rendezvous without libuv and then failed Gloo device initialization with a file rendezvous. WSL Ubuntu 22.04 with Python 3.13.5 and the PyTorch 2.9.1 CPU wheel supported Gloo on two local processes. These workers share one machine. A subsequent two-GPU check is described below. All distributed checks used one host at a time.

All six two-process CPU fits completed. The split fingerprint, macro AP and final-block L2 changes matched the single-GPU report for each run. The largest absolute pooled AP difference was below 0.000003. See `reports/esm/cpu-2.json`. This checks distributed execution and approximate numerical agreement. The two runs use different hardware and cannot establish a scaling speedup.

To reproduce the CPU check with an existing Python 3.13 interpreter in WSL, install Linux wheels in a separate directory from PowerShell. Keep the same local weights and archive.

```powershell
uv pip install --target .local/esm-wslpkgs --python-platform x86_64-unknown-linux-gnu --python-version 3.13 --no-build --torch-backend=cpu torch==2.9.1 transformers==4.57.6 biopython==1.89 scikit-learn==1.10.0 numpy==2.5.5 scipy==1.18.1 pyarrow==26.0.1
```

Then launch two CPU workers from the repository root inside WSL.

```bash
export PYTHONPATH=src:.local/esm-wslpkgs HF_HOME=.local/esm-hf OMP_NUM_THREADS=2
GLOO_SOCKET_IFNAME=lo python3.13 -m torch.distributed.run --nnodes=1 --nproc-per-node=2 --master-addr=127.0.0.1 --master-port=29854 --module research.esm.pilot --cpu
```

Run `python -m research.esm.compare reports/esm/cuda-1.json reports/esm/cpu-2.json` to recompute the six matched differences. This command checks the data, configuration and pair counts. It does not establish device identity or speedup.

The separate NCCL example below requires two visible CUDA devices and an activated Linux environment with a compatible GPU build. It excludes the CPU wheels from the Python path.

```bash
export PYTHONPATH=src HF_HOME=.local/esm-hf OMP_NUM_THREADS=2
CUBLAS_WORKSPACE_CONFIG=:4096:8 python -m torch.distributed.run --standalone --nnodes=1 --nproc-per-node=2 --module research.esm.pilot
```

For a fresh Linux host, [two_gpu.sh](two_gpu.sh) checks for two distinct CUDA device UUIDs of the same model and NCCL, records the device count without storing UUIDs, runs one worker then two workers, and compares results. Confirm that both devices are full physical GPUs, with no partitioning or virtualization that changes this interpretation. The two-device execution completed on the host described below. It makes no deployment or billing calls. See the [infrastructure notes](../../docs/INFRASTRUCTURE.md).

## Two-GPU experiment

A single Linux host provided two NVIDIA GeForce RTX 3070 devices with 8 GiB each. Both devices showed activity during distributed training. The script confirmed two distinct device UUIDs, CUDA 12.8 and NCCL 2.27.5. The host ran Python 3.11.14 with PyTorch 2.9.1+cu128. Six fits used one GPU and six used both GPUs on the same host, with identical seed and split settings. No second host was involved.

| Aggregate across the six fits | One GPU | Two GPUs |
|---|---:|---:|
| Frozen mean per-complex AP | 0.529911 | 0.529911 |
| Final-block mean per-complex AP | 0.587926 | 0.587926 |
| Sum of rank-zero training times in seconds | 6.052 | 6.596 |

Maximum absolute differences across corresponding runs were zero for macro AP, 0.000002366 or less for pooled AP and below 0.00000012 for final-block L2 change. These checks concern reproducibility of the computational path. Rank-zero times exclude setup, model loading, evaluation and deployment. One sequential pair of runs with a small model cannot estimate scaling efficiency. For this pilot one GPU took less time.

For a portable subset, run `python -m research.esm.prepared` from the root with `PYTHONPATH=src` in the installed CPU application environment. This reads the pinned public archive and checks the exact serialized examples before compression. The local XZ file contains derived public training and development data. Keep it out of source control. The remote run used this subset after canceling a slow full-archive transfer. Both paths enforce the same study definition and split. The [SAbDab2 dataset](https://doi.org/10.5281/zenodo.23343734) attribution and license above apply to this derivative.

Reproduce in a clean Linux workspace with the subset at .local/esm-split.json.xz and the PyTorch image `pytorch/pytorch:2.9.1-cuda12.8-cudnn9-runtime`. The observed image digest was `sha256:7b324d212a4450795b49edba9949b7cdc72429148a64e974334bfe5774d51385`.

```bash
python -m pip install transformers==4.57.6 biopython==1.89 scikit-learn==1.8.0 numpy==2.3.5 scipy==1.17.1 pyarrow==26.0.1 pytest==9.2.0
export PYTHONPATH=src OMP_NUM_THREADS=2 ADCLENS_ESM_SPLIT=.local/esm-split.json.xz
python -m pytest -q research/esm
bash research/esm/two_gpu.sh
```

The host, single-device, two-device and comparison reports are JSON files under reports/esm. Compare the split fingerprint and per-arm metrics. Do not interpret near-equal summary scores as proof of identical predictions.

## Does ESM-2 add information beyond the position control?

This exploratory follow-up reuses the 24 development complexes. Run the pilot with `--position-audit` and the verified subset. A separate `cuda-1-position.json` keeps the original report intact. We added each ESM-2 logit to the log odds of the training-only position estimate, with a fixed weight of one on each term. This is a ranking heuristic. The scores can double-count position-related information and cannot be interpreted as probabilities.

| Ranked by | Macro AP | Pooled AP |
|---|---:|---:|
| IMGT position | 0.6450 | 0.5822 |
| Frozen ESM-2 alone | 0.5299 | 0.5013 |
| Last block tuned alone | 0.5879 | 0.5644 |
| Position plus frozen ESM-2 | 0.6279 | 0.5960 |
| Position plus tuned ESM-2 | 0.6400 | 0.6091 |

The paired macro AP difference for tuned ESM-2 plus position versus position alone was −0.00508. The conditional percentile interval was [−0.02821, 0.01784] using the same complex-level bootstrap. Reusing this split after reviewing the baseline makes this a development result. Pooling residues creates cross-complex comparisons and gives a different answer. For selecting residues within a new antibody, keep macro AP primary. A pooled improvement cannot establish better ranking within individual complexes.

### Model choice

- Keep the [ESM-2](https://huggingface.co/biohub/esm2_t6_8M_UR50D) last-block experiment as a reproducible comparator. The small effective sample is 80 fitting complexes. Individual residues are dependent.
- Test frozen [ESM C 300M](https://huggingface.co/biohub/ESMC-300M) features before updating its weights. Use the same pairing, masks, position comparator and fixed evaluation budget. A larger sequence encoder alone cannot tell which antigen was supplied if the model sees only antibody sequences.
- Defer [ESM3](https://doi.org/10.1126/science.ads0018) until a multimodal input available at inference is defined. Supplying bound coordinates used to construct the contact labels would compromise the task. Check checkpoint-specific terms before distributing any weights. Neither ESM C nor ESM3 was fine-tuned. The subsequent QC audit evaluated frozen ESM C.
- If antigen sequences are available, compare a paired encoder to the antibody-only control, with antigen family and antibody family held out together. Include a shuffled-antigen diagnostic and evaluate antibodies observed with multiple antigens. A missing observed interaction is an unknown label. If only VH and VL are available, target a general propensity for contact rather than an antigen-specific prediction.

## Held-out structures and sequence quality checks

### Historical contact control

We evaluated the original position-only comparator without changing its smoothing or the 4.5 Å definition. The 80 fitting complexes and 24 development complexes came from official training data. In the official test partition we selected one paired antibody per distinct protein complex in SHA-256 filename order. We blocked shared PDB IDs, antibody and antigen cluster IDs, paired cluster IDs, individual chain IDs and exact sequences against the original 104 and previously selected evaluation cases. All 60 selected complexes passed mapping and had positive labels. The development Macro AP replayed at 0.6450.

| Assessment | Complexes | Position Macro AP |
|---|---:|---:|
| Official test subset | 60 | 0.6504 |
| Also excluding overlap with the earlier contacts command | 36 | 0.6306 |
| Separately excluding highly similar chains | 41 | 0.6552 |

The earlier contacts command requested 64 training and 24 test structures. Ten files in the 60 had already appeared in that separate analysis. Excluding all shared guard keys against those 88 requests left 36. The separate 41-case sensitivity check excluded a complex if any heavy, light or antigen sequence reached 0.90 similarity against its corresponding category among the original 104. Similarity is longest common subsequence length divided by the longer sequence length. This conservative match measure differs from conventional aligned identity. Maximum values were 0.924, 0.972 and 0.448, respectively. Both secondary subsets were defined during review. They overlap and cannot be counted as independent replications.

The full 60-case conditional 95% bootstrap interval was [0.6010, 0.6970]. The unit of resampling was the complex. Cluster separation within SAbDab2 does not establish independent curation, disjoint ancestry or absence from model pretraining. These test cases are now exposed. Reserve new data for future model selection.

### Frozen encoder comparison

The question here is whether archival sequence representations contain enough information to flag a mislabeled chain or recover its **existing IMGT annotations**. This is a technical QC task. None of the three encoders was trained or evaluated for ADC potency, binding or antigen-specific contacts in this comparison. Do not compare the percentages to contact AP.

| Method | Chain balanced accuracy, 120 chains | Numbering, 60 pairs | Earlier study excluded, 36 | Similarity filter, 41 |
|---|---:|---:|---:|---:|
| Raw sequence index | — | 59.83% | — | — |
| Nearest global alignment | — | 96.52% | 96.49% | 96.52% |
| Frozen ESM-2 8M | 96.67% | 94.25% | 94.09% | 93.71% |
| Frozen [AntiBERTy](https://huggingface.co/jeffruffolo/AntiBERTy) | 97.50% | 92.64% | 92.24% | 91.95% |
| Frozen [ESM C 300M](https://huggingface.co/biohub/ESMC-300M) | 100.00% | 97.44% | 97.19% | 97.13% |

We discarded task heads and checked encoder loading. Each chain was processed separately in evaluation mode. Residues excluded padding and special tokens. For chain classification, compare the normalized mean representation with the two normalized class centroids from the original 80 pairs by cosine similarity. For numbering, condition on the true chain role and compare each residue with the mean representation at each annotated position for that role. Count exact matches including insertion codes. Average within chains and then within complexes. Independent assignments can repeat positions and cannot replace a validated numbering tool. Only complete, pre-numbered domains were included. AntiBERTy includes a chain classification head in its checkpoint, so previous exposure to a related task is plausible.

The simple index comparator uses the most frequent label per role and sequence offset. The stronger alignment comparator uses the best same-role global alignment in the fitting set with match +2, mismatch −1, gap open −5 and extension −1. We use the first optimal alignment and count unmapped query positions as errors. The alignment comparison was added after the initial QC run. The ESM C advantage was 0.92 percentage points with a conditional paired percentile interval of [0.30, 1.51] points on 60 complexes. Both bootstrap calculations use 10,000 draws with seed 2718. They omit training variation and multiplicity corrections. Treat the comparison as exploratory. Peak PyTorch allocation for ESM C was about 1.32 GiB on the local RTX 2070 SUPER. No model runs in the default laboratory.

### Reproduce the follow-up

Use the original pilot environment and verified ESM-2 checkpoint above. Start in the repository root. Keep Transformers 5 in a separate target directory. Check each model's terms before use. No remote Python model code is required.

```powershell
$py = ".local/esm-venv/Scripts/python.exe"
$env:PYTHONPATH = "src"
& $py -m research.esm.prepared
& $py -m research.esm.holdout
uv pip install --python $py --target .local/qcdeps transformers==5.27.1
$env:PYTHONPATH = ".local/qcdeps;src"
@'
from huggingface_hub import snapshot_download
for repo, rev in [
    ("jeffruffolo/AntiBERTy", "d582006e0c7dc6917d26fa60740a357e8df7b466"),
    ("biohub/ESMC-300M", "9f21f03f410cff40d1e189d622364f1c2df59eef"),
]:
    snapshot_download(repo, revision=rev, local_dir=".local/qc/" + repo.split("/")[1],
                      allow_patterns=["*.json", "vocab.txt", "model.safetensors"])
'@ | & $py -
$env:HF_HUB_OFFLINE = "1"
$env:OPENBLAS_NUM_THREADS = "1"
& $py -m research.esm.sequence_qc
```

The original and held-out data caches in `.local` contain derived sequence and annotation records. Keep them private. The JSON files in `reports/esm` include the held-out file list and aggregate results. Avoid redistributing model weights.
