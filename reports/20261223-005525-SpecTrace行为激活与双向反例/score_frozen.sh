#!/bin/bash
set -euo pipefail
ref=$1
g=trace-$ref
until [[ $(find "$g/runs" -path '*/baseline_output/*/*.json' | wc -l) -eq 10 ]]; do sleep 15; done
test "$(find "$g/raw" -maxdepth 2 -name final.py -o -name error.txt | wc -l)" = 10
(cd SpecTrace; sha256sum -c ../freeze.sha256) > "$g.check"
sha256sum "$g"/runs/*/baseline_output/*/*.json > "$g.submissions"
bash SpecTrace/launch.sh trace "$ref" 3 4 5 > "$g.score.log" 2>&1
sha256sum -c "$g.submissions" >> "$g.check"
