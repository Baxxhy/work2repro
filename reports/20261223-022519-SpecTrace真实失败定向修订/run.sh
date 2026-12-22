#!/bin/bash
# Run from the new experiment directory on 4x3090, with the archived SpecTrace source in ./SpecTrace.
set -euo pipefail
umask 077
export SPECTRACE_BASE="${SPECTRACE_BASE:-$PWD/../../20261223-013923-SpecTrace自主见证与独立反例/final}"
export SPECTRACE_DIAGNOSIS="${SPECTRACE_DIAGNOSIS:-$PWD/..}"
cmp SpecTrace/lite10.tsv "$SPECTRACE_BASE/SpecTrace/lite10.tsv"
both(){
    local pids=() ref pid
    for ref in gold mutant; do
        JOBS=4 bash SpecTrace/launch.sh trace "$ref" "$@" >"trace-$ref.$1.log" 2>&1 &
        pids+=("$!")
    done
    for pid in "${pids[@]}"; do wait "$pid"; done
}
(cd SpecTrace && sha256sum -c ../freeze.sha256)
both 1 2
python3 freeze.py "$SPECTRACE_BASE"
unset SPECTRACE_BASE SPECTRACE_DIAGNOSIS
both 3 4 5
for ref in gold mutant; do sha256sum -c "trace-$ref.submissions"; done
