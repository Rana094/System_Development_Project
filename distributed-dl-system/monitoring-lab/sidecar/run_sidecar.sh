#!/usr/bin/env bash
# Manually run on the selected host. No pip/install/systemctl/SSH/agent changes.
set -euo pipefail
sidecar_root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
export PYTHONDONTWRITEBYTECODE=1
exec python3 "$sidecar_root/serve.py" "$@"
