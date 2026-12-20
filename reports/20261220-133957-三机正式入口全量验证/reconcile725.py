from pathlib import Path
import json,sys,collections,os,subprocess
home=Path.home()/'Baxxhy/BugReproduce'
m=json.loads((home/'bench_preflight/bench_manifest.json').read_bytes())
h=m['host']
order={'tdd':'r3 dj1 dj2 fix1 net1 retrycpu retrypep retrysym2 retrysource net2 retryowner retrydecorator retryextra','swt':'r1 fix1 retrytrace retrycmd retryclassic retryslow retryextra retrycompat retryseries retryscm retrydask retrytex retrydvi retryfont retryrng1 retryrng2 retrychild'}
for ds,trials in order.items():
 selected={}
 for t in trials.split():
  run=f'all725_{h}_{ds}_{t}'
  p=Path('evidence')/h/(run+'.json')
  if not p.exists():continue
  j=json.loads(p.read_bytes())
  for i,r in j['rows'].items():selected[i]=dict(r,run=run)
 missing=sorted(set(m['cases'][ds])-set(selected))
 bad=[i for i,r in selected.items() if r['resolved']!=True]
 print(ds,len(selected),'missing',len(missing),missing[:2],'bad',len(bad),bad[:10],flush=True)
 Path(f'{h}_{ds}_joined.json').write_text(json.dumps(selected,sort_keys=True))
 if ds!='tdd' or missing or bad or len(sys.argv)<2:continue
 name='combined725_'+h+'_'+sys.argv[1]
 dest=Path(name).resolve()
 dest.mkdir()
 for i,r in selected.items():
  rel=Path('gold')/i/'report.json'
  src=Path(r['run'])/'logs/run_evaluation'/r['run']/rel
  target=dest/'logs/run_evaluation'/name/rel
  target.parent.mkdir(parents=True)
  import hashlib,shutil
  assert hashlib.sha256(src.read_bytes()).hexdigest()==r['report_sha256']
  shutil.copyfile(src,target)
 (dest/'sources.json').write_text(json.dumps({i:r['run'] for i,r in selected.items()}))
 job=json.loads(Path(run if Path(run).exists() else f'all725_{h}_tdd_r3','job.json').read_bytes())
 env=dict(os.environ,DOCKER_HOST=m['docker_host'],PYTHONPATH=str(home/'TDD-Bench-Verified')+os.pathsep+str(home))
 env.pop('DOCKER_CONTEXT',None)
 subprocess.run([job['command'][0],'-Bc','''
from tddbench.harness.run_evaluation import make_run_report
import json,docker,sys
from pathlib import Path
data=json.loads(Path(sys.argv[1]).read_bytes())
preds={x['instance_id']:dict(instance_id=x['instance_id'],model_patch=x['test_patch'],model_name_or_path='reference') for x in data}
assert len(preds)==len(data)==449
make_run_report('gold',preds,data,docker.from_env(timeout=900),Path.cwd().name)
''',str(home/m['datasets'][ds])],cwd=dest,env=env,check=True)
