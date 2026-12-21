#!/usr/bin/env bash
# Temporary loopback-only S3 service and a single Airflow DAG test on synthetic inputs.
set -euo pipefail
umask 077
P="${ADCLENS_TOOLS:-$HOME/.cache/adclens}"
work="$(mktemp -d "$P/smoke.XXXXXXXX")"
echo "$work"
export AIRFLOW_HOME="$P/airflow"
export AIRFLOW__CORE__LOAD_EXAMPLES=False
export AIRFLOW__CORE__DAGS_FOLDER="$work/dags"
mkdir "$work/dags"
cp workflow/airflow_dag.py "$work/dags/"
export ADCLENS_WORKER="$P/wf/bin/python"
export ADCLENS_PIPELINE="$(realpath workflow/pipeline.py)"
export ADCLENS_OUTPUT="$work/out"
export ADCLENS_KEY="$(openssl rand -hex 10)" ADCLENS_SECRET="$(openssl rand -hex 24)"
export ADCLENS_S3=loopback
export PATH="$P/wf/bin:$P/bin:$PATH"
mkdir "$work/storage"
AWS_ACCESS_KEY_ID="$ADCLENS_KEY" AWS_SECRET_ACCESS_KEY="$ADCLENS_SECRET" S3_BUCKET=adclens-demo \
  "$P/bin/weed" mini -dir="$work/storage" -ip=127.0.0.1 -ip.bind=127.0.0.1 -s3.port=18333 \
    -volume.max=8 -master.volumeSizeLimitMB=64 -admin.ui=false -webdav=false >"$work/storage.log" 2>&1 &
pid=$!
trap 'kill "$pid" 2>/dev/null || true; wait "$pid" || true' EXIT
for _ in {1..45}; do
  kill -0 "$pid"
  if [[ "$(curl --noproxy '*' -s -o /dev/null -w '%{http_code}' http://127.0.0.1:18333/ || true)" == 403 ]]; then break; fi
  sleep 1
done
[[ "$(curl --noproxy '*' -s -o /dev/null -w '%{http_code}' http://127.0.0.1:18333/)" == 403 ]]
"$P/air/bin/python" "$work/dags/airflow_dag.py" >"$work/air.log" 2>&1
cat "$work/out/roundtrip.json"
cat "$work/out/validated.json"
