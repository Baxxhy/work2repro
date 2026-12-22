#!/bin/bash
set -euo pipefail
ref=$1
g=trace-$ref
until grep -q 'Pipeline completed' "release/$g.log";do sleep 10;done
test "$(find "release/$g/raw" -maxdepth 2 -name final.py -o -name error.txt | wc -l)" = 10
cd final
JOBS=3 bash SpecTrace/continue.sh trace "$ref" 1 2 >"$g.log" 2>&1
bash ../score_frozen.sh "$ref"
