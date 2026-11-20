#!/usr/bin/env bash
# Foreground entrypoint; explicit MONITORING_MODE=live/hybrid and source config required.
set -euo pipefail
monitoring_root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
cd "$monitoring_root"
export PYTHONDONTWRITEBYTECODE=1
export PYTHONPATH="$monitoring_root/backend"
exec "$monitoring_root/.venv/bin/python" -m monitoring
