set -eu
source env.sh
python - <<'PY'
import json,hashlib
from pathlib import Path
for k in json.load(open('experiment_config.json'))['smoke']:
 p=Path('.runs/smoke7',k)
 assert json.load(open(p/'done.json'))['valid'] and json.load(open(p/'cleanup.json'))['rc']==0
 s=json.load(open('.scores/smoke7/'+k+'.json'))
 assert all(s['sha'][a]==hashlib.sha256((p/(a+'.py')).read_bytes()).hexdigest() for a in ('draft','final'))
 assert len(s['results']['final'])>=2
assert len([l for l in open('check.log') if l.strip().endswith(' ok')])==40
assert not Path('.runs/formal').exists()
PY
date >freeze.log
sha256sum deepagents_base/*py deepagents_base/schema.json *.sh manifest.json experiment_config.json requirements.txt sample.txt >freeze.sha256
tmux new -ds daformal "cd '$PWD';bash launch.sh"
