#!/bin/bash
set -eu
cd "$(dirname "$0")"
py=../.venv/bin/python
# Use at most one newly available slot until both initial queues have drained.
while [ ! -f new_replay/pipeline_stats.json ] && [ ! -f replay/pipeline_stats.json ]; do
    if grep -qF '[done 29/34]' replay.log || grep -qF '[done 20/25]' new_replay.log; then break; fi
    if ! kill -0 "$(cat finish.pid)" 2>/dev/null; then exit 1; fi
    sleep 15
done
"$py" -u supplement.py extra1 1
while [ ! -f recovered.json ]; do
    if ! kill -0 "$(cat finish.pid)" 2>/dev/null; then exit 1; fi
    sleep 15
done
if "$py" - <<'PY'
from supplement import *
ks={tuple(x) for x in read(root/'extra1_gen/run_metadata.json')['spec_subset']}
sys.exit(0 if set(identify())-ks else 2)
PY
then
    "$py" -u supplement.py extra2 4
else
    code=$?
    if [ "$code" -ne 2 ]; then exit "$code"; fi
fi
"$py" -u supplement.py combine
