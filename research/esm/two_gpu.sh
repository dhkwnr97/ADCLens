#!/usr/bin/env bash
# Run inside a prepared Linux environment on ONE host. No cloud API calls.
set -euo pipefail
export PYTHONPATH=src OMP_NUM_THREADS=2 CUBLAS_WORKSPACE_CONFIG=:4096:8
export HF_HOME=.local/esm-hf
mkdir -p reports/esm
for file in cuda-1.json cuda-2.json host.json comparison.json; do
  if [[ -e "reports/esm/$file" ]]; then
    echo "Use a fresh workspace. Existing result $file" >&2
    exit 2
  fi
done
python - <<'PY'
import json
from pathlib import Path

import torch

if not torch.distributed.is_nccl_available() or torch.cuda.device_count() != 2:
    raise SystemExit("Expected two visible CUDA devices and NCCL")
properties=[torch.cuda.get_device_properties(i) for i in range(2)]
unique=len({str(device.uuid) for device in properties})
if unique!=2 or properties[0].name!=properties[1].name:
    raise SystemExit("Expected two distinct, same-model CUDA devices")
metadata=dict(unique_cuda_devices=unique,model=properties[0].name,torch=torch.__version__,
              nccl=torch.cuda.nccl.version(),cuda=torch.version.cuda)
Path("reports/esm/host.json").write_text(json.dumps(metadata, indent=2))
print(metadata)
PY
test -f "${ADCLENS_ESM_SPLIT:-data/raw/SAbDab2_v0.3.0/splits.tar.gz}"
python -m research.esm.pilot --fetch-only
python -m research.esm.pilot
python -m torch.distributed.run --standalone --nnodes=1 --nproc-per-node=2 --module research.esm.pilot
python -m research.esm.compare reports/esm/cuda-1.json reports/esm/cuda-2.json | tee reports/esm/comparison.json
