#!/usr/bin/env bash
set -euo pipefail
PROJECT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
export PYTHONDONTWRITEBYTECODE=1
exec "$PROJECT_DIR/.venv/bin/python" "$PROJECT_DIR/scripts/service.py" stop "$@"
