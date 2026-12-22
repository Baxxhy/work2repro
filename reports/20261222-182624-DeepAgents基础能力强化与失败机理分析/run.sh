set -eu
source env.sh
while tmux has-session -t da2smoke3 2>/dev/null;do sleep 5;done
python smokecheck3.py >smokecheck.log
python - <<'PY'
from regression import *
for p in [*Path('.runs/fixture3').iterdir(),*Path('.runs/smoke3_B2').iterdir()]:
 d=read(p/'done.json');s=inspect(p)
 assert d['status']=='normal' and all(not s.get(f) for f in ['missing_results','extra_results','duplicate_ids','history_error'])
PY
date >start.log
python -u batch.py >batch.log 2>&1
