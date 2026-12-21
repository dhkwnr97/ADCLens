#!/usr/bin/env bash
set -euo pipefail
# Allowlist the build context. Never transmit a raw data directory to the daemon.
work="$(mktemp -d)"
trap 'rm -f "$work/requirements.txt"; rmdir "$work"' EXIT
UV_PROJECT_ENVIRONMENT="$work/env" uv export --frozen --no-dev --no-emit-project > "$work/requirements.txt"
tar --exclude='__pycache__' -cf - pyproject.toml README.md src/adclens infra/Dockerfile infra/check.py -C "$work" requirements.txt |
  docker build -f infra/Dockerfile -t adclens-preview:0.2.0 -
docker run --rm --network none --read-only --tmpfs /tmp:rw,size=32m adclens-preview:0.2.0
