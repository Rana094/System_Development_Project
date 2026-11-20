#!/usr/bin/env bash
# Prepare local deployment artifacts only. Never connects to or installs on a Pi.
set -euo pipefail
monitoring_root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
monitoring_bundle="$monitoring_root/var/sidecar-bundle"
if [[ -e "$monitoring_bundle" ]]; then
  echo 'Bundle already exists; preserve it. Review or move it manually before packaging again.' >&2
  exit 1
fi
mkdir -p "$monitoring_bundle"
cp "$monitoring_root/sidecar/linux_metrics.py" "$monitoring_root/sidecar/serve.py" "$monitoring_root/sidecar/run_sidecar.sh" "$monitoring_root/sidecar/monitoring-sidecar.service.example" "$monitoring_bundle/"
printf 'Prepared local bundle: %s\nNo files copied to Pis.\n' "$monitoring_bundle"
