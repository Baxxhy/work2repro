#!/bin/bash
# Run on the local coordinator. Only the pinned 7985 reference test gets live sites.
set -euo pipefail
cd "$(dirname "$0")"
unset PYTHONOPTIMIZE
run_id="$(date -u +%Y%m%dT%H%M%S)$$"
echo "Run $run_id"
targets=(local qmx 4x3090)
if (( $# )); then targets=("$@"); fi
rc=0
for host in "${targets[@]}"; do
    echo "Checking $host"
    "$HOME/miniconda3/envs/swtbench/bin/python" -Bu live_pair.py "$host" "$run_id" || rc=1
done
exit "$rc"
