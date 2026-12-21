# Optional workflow and infrastructure checks

The local Excel application and the CPU command line work without any of these services. The following checks exercised synthetic data on a single Windows desktop using WSL Ubuntu 22.04.5. Run commands from the project root inside Linux. Use a dedicated environment. Keep private study files out of the build context and the synthetic workflow.

## Orchestration and storage

Snakemake expresses dependencies between artifacts and reuses unchanged outputs. A single Airflow task launches that workflow. DuckDB reads the resulting Parquet files and verifies the two expected summaries. A temporary SeaweedFS service exposes an S3-compatible endpoint on loopback. The worker compares SHA-256 digests after writing and reading three objects.

The following setup uses uv, OpenSSL, curl and Python 3.11. Create each environment once. Airflow and the worker have separate dependencies. Repeat the worker installation after package changes.

```bash
export P="$HOME/.cache/adclens"
mkdir -p "$P/bin"
export PATH="$P/bin:$PATH"
uv venv --python 3.11 "$P/wf"
uv pip install --python "$P/wf/bin/python" snakemake==9.27.2 boto3==1.45.5 duckdb==1.5.6 pytest .
uv venv --python 3.11 "$P/air"
curl -fsSL https://raw.githubusercontent.com/apache/airflow/constraints-3.1.8/constraints-3.11.txt -o "$P/air.constraints"
uv pip install --python "$P/air/bin/python" apache-airflow==3.1.8 --constraint "$P/air.constraints"
AIRFLOW_HOME="$P/airflow" "$P/air/bin/airflow" db migrate
curl -fsSL https://github.com/seaweedfs/seaweedfs/releases/download/4.58/linux_amd64.tar.gz -o "$P/bin/weed.tar.gz"
echo "3cb3b788cd8fee3405599af32ac06a47f19d9087b4beed57239befe765f2b7d7  $P/bin/weed.tar.gz" | sha256sum -c - && tar xzf "$P/bin/weed.tar.gz" -C "$P/bin" weed
"$P/wf/bin/python" -m pytest -q workflow/test_pipeline.py
bash workflow/local_check.sh
```

The script creates a fresh private directory, generates temporary credentials and waits for anonymous access to be denied on port 18333. The Airflow test runs the DAG locally and stops the temporary storage process on exit. The printed working directory holds logs and synthetic data. Both paired examples had three observations. The cell ratio was 2.0 and the DAR fraction was 0.85. The cache test verified that a second unchanged invocation preserved the summary modification time. No persistent scheduler, external S3 account, managed warehouse or fault-tolerance test was involved.

## Container and Kubernetes jobs

Use a local Linux Docker daemon, uv, OpenSSL, [kind](https://kind.sigs.k8s.io/), [k3d](https://k3d.io/) and [kubectl](https://kubernetes.io/docs/tasks/tools/). The observed versions were Docker 28.1.1, kind 0.33.0 and k3d 5.9.0. Select a kubectl version within the supported minor-version range for each server. The observed client was 1.38.0, outside the recommended range for the K3s server. The successful local check does not establish client compatibility beyond these commands.

```bash
docker info
uv lock --check
bash infra/build.sh
mkdir -p reports/infra
bash infra/cluster_check.sh kind reports/infra/first-kind
bash infra/cluster_check.sh k3s reports/infra/first-k3s
```

Use a fresh output path for each run. The build exports hashed runtime dependencies from uv.lock and sends only the worker sources and build files to Docker. The image runs as an unprivileged user. The standalone check disables networking. Kubernetes jobs use a read-only root, a writable temporary directory and a local image. The scripts use isolated kubeconfigs and random cluster names. The K3s API binds to loopback port 16543. Exit traps delete the temporary clusters. After a host interruption inspect `kind get clusters` and `k3d cluster list` before any cleanup.

The kind Job ran on a Kubernetes 1.37.0 control-plane node. The K3s Job used one server and one agent running v1.35.5+k3s1, with explicit placement on the agent. Both produced the expected ratios. Worker, version, image and result files are saved locally. Both K3s nodes shared one physical machine. No physical laptop, ARM64 node or multi-host networking was tested.

## Research environments

The [ESM-2 experiment](../research/esm/README.md) has independent CPU and CUDA environments. Its NCCL run used two devices on one host. The [redocking experiment](../research/cadd/README.md) uses a separate Linux environment and public structure files. These experiments run independently of the web workspace. They have no credentials or cloud deployment logic in the application.
