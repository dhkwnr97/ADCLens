#!/usr/bin/env bash
# Disposable, single-host Kubernetes smoke test with a private kubeconfig.
set -euo pipefail
umask 077
mode="${1:?Specify kind or k3s}"
out="${2:?Specify a fresh output directory}"
mkdir "$out"
out="$(realpath "$out")"
run="$(mktemp -d)"
export KUBECONFIG="$run/config"
name="adclens-$mode-$(openssl rand -hex 4)"
image=adclens-preview:0.2.0
docker image inspect "$image" --format '{{.Id}}' > "$out/image.txt"
case "$mode" in
  kind)
    trap 'kind delete cluster --name "$name"; rm -f "$KUBECONFIG"; rmdir "$run"' EXIT
    kind create cluster --name "$name" --kubeconfig "$KUBECONFIG" --wait 120s
    kind load docker-image "$image" --name "$name"
    expected="$name-control-plane"
    ;;
  k3s)
    trap 'k3d cluster delete "$name"; rm -f "$KUBECONFIG"; rmdir "$run"' EXIT
    k3d cluster create "$name" --servers 1 --agents 1 --api-port 127.0.0.1:16543 \
      --kubeconfig-update-default=false --kubeconfig-switch-context=false \
      --k3s-arg '--disable=traefik@server:0' --wait --timeout 160s
    k3d kubeconfig get "$name" > "$KUBECONFIG"
    k3d image import "$image" -c "$name"
    expected="k3d-$name-agent-0"
    ;;
  *) echo "Use kind or k3s" >&2; exit 2 ;;
esac
kubectl get nodes -o custom-columns=NAME:.metadata.name,VERSION:.status.nodeInfo.kubeletVersion > "$out/nodes.txt"
sed "/restartPolicy: Never/a\\      nodeSelector:\\n        kubernetes.io/hostname: $expected" infra/job.yaml | kubectl create -f -
kubectl wait --for=condition=complete --timeout=180s job/adclens-paired
kubectl logs job/adclens-paired | tee "$out/result.json"
kubectl get pods -l job-name=adclens-paired -o custom-columns=WORKER:.spec.nodeName,STATE:.status.phase,IMAGE:.status.containerStatuses[0].imageID | tee "$out/worker.txt"
grep -Eq "^$expected[[:space:]]+Succeeded[[:space:]]" "$out/worker.txt"
