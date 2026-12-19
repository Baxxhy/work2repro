from pathlib import Path as P
import os
os.chdir(P.home()/'Baxxhy/BugReproduce')
import json
def read(p):return json.loads(P(p).read_text())
d={}
def reg(root):
 return {i:a['image'] for i,a in read(root+'/.runtime/official_container_registry.json')['instances'].items() if a['image'].startswith('exec.eval.x86_64.')}
if P('rq4_top3_flex_123_20261217').is_dir():
 d['registry']=reg('brt6')
 d['rq4']=reg('rq4_top3_flex_123_20261217/brt6')
 m=next(P('brt6/results/runs').glob('trait_claude*276*/evaluation'))
 d['recovery']={p.parent.name:read(p)['configured_image'] for p in m.glob('error*/official_workspace/run_instance_swt_logs/*/pred_pre*/*/environment_fingerprint.json')}
 d['rq4_bm']={p.parent.name:read(p)['configured_image'] for p in P('rq4_top3_flex_123_20261217/runs/bm25/evaluation/official_workspace/run_instance_swt_logs').glob('*/pred_pre*/*/environment_fingerprint.json')}
 d['smoke_success']=read('swt-bench/evaluation_results/gold.qmx-swtverified-smoke-003.json')['resolved_ids']
 import subprocess
 c="import pyarrow.parquet as p,json;print(json.dumps(p.read_table('SWT-bench-Verified/data/test-00000-of-00001.parquet',columns=['instance_id']).column(0).to_pylist()))"
 proc=subprocess.run([str(P.home()/'anaconda3/envs/swtverified/bin/python'),'-IB','-c',c],text=True,capture_output=True)
 if proc.returncode==0:d['verified']=json.loads(proc.stdout)
else:
 d['registry']=reg('brt6-latest')
 d['files']=[x.name for x in P('swt-environments').glob('*.json')]
 d['wheels']=[(P(x)/'runtime/wheels/roman-3.3-py2.py3-none-any.whl').exists() for x in ['brt6','brt6-latest','tait_tdd_ablation_20261217/brt6']]
print(json.dumps(d))
