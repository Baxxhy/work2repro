#!/bin/bash
# A separate process may start this while generation runs. Never change a certificate.
set -euo pipefail
cd "$(dirname "$0")/.."
method=$1
for ref in gold mutant; do
    group=$method-$ref
    until [[ -d $group/runs ]] && [[ $(find "$group/runs" -path '*/baseline_output/*/*.json' | wc -l) == 10 ]]; do sleep 15; done
    (cd SpecTrace && sha256sum -c ../freeze.sha256) > "$group.check"
    sha256sum "$group"/runs/*/baseline_output/*/*.json > "$group.submissions"
    bash SpecTrace/launch.sh "$method" "$ref" 3 4 5 > "$group.score.log" 2>&1
    sha256sum -c "$group.submissions" >> "$group.check"
done
