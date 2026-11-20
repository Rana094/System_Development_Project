#!/usr/bin/env bash
set -euo pipefail
PROJECT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
if [[ ! -x "$PROJECT_DIR/.venv/bin/python" ]]; then
  echo "Create monitoring-lab/.venv and install requirements.lock.txt first; see README.md." >&2
  exit 1
fi
export PYTHONDONTWRITEBYTECODE=1
exec "$PROJECT_DIR/.venv/bin/python" "$PROJECT_DIR/scripts/service.py" start "$@"
