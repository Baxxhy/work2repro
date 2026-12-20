#!/usr/bin/env bash
set -euo pipefail
root="$(cd "$(dirname "$0")" && pwd)"
if [[ -x "$root/.venv/bin/python3" ]]; then
    exec "$root/.venv/bin/python3" -B "$root/synthesize.py" "$@"
fi
exec python3 -B "$root/synthesize.py" "$@"
