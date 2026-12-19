from pathlib import Path as P
import os
os.chdir(P.home()/'Baxxhy/BugReproduce')
import json,hashlib
def tree(p):
 return {str(x.relative_to(p)):hashlib.sha256(x.read_bytes()).hexdigest() for x in sorted(p.rglob('*.py'))}
d={'swt':tree(P('brt6/evaluation/vendor/swtbench/src')),'tdd':tree(P('TDD-Bench-Verified/tddbench/harness')),'standalone_swt':tree(P('swt-bench/src'))}
if P('swt-environments').exists():
 d['verified']={x['instance_id']:x['base_commit'] for x in json.load(open('swt-environments/swt433_official_eval.json'))}
 d['active_tdd']=tree(P('tait_tdd_ablation_20261217/brt6/Tait/vendor/TDD-Bench-Verified/tddbench/harness'))
elif P('SWT-bench-Verified').exists():
 import subprocess
 d['active_swt']=tree(P('rq4_top3_flex_123_20261217/brt6/evaluation/vendor/swtbench/src'))
 c="import pyarrow.parquet as p,json;print(json.dumps({x['instance_id']:x['base_commit'] for x in p.read_table('SWT-bench-Verified/data/test-00000-of-00001.parquet',columns=['instance_id','base_commit']).to_pylist()}))"
 d['verified']=json.loads(subprocess.check_output([str(P.home()/'anaconda3/envs/swtverified/bin/python'),'-IB','-c',c]))
else:
 d['active_tdd']=tree(P('brt6/Tait/vendor/TDD-Bench-Verified/tddbench/harness'))
print(json.dumps(d))
