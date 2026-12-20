import os,sys,json,time,subprocess,shutil,hashlib,random
from pathlib import Path
here=Path.cwd().resolve()
root=Path.home()/'Baxxhy/BugReproduce'
host=sys.argv[1]
mp=root/'bench_preflight/bench_manifest.json'
doc=json.loads(mp.read_text())
assert doc['host']==host
os.environ.pop('DOCKER_CONTEXT',None)
os.environ.update(DOCKER_HOST=doc['docker_host'],BRT_BENCH_OFFLINE='1',HF_DATASETS_OFFLINE='1',HF_HUB_OFFLINE='1',BRT_SWT_LOCAL_REPOS=str(root/'swe_repos'),BRT_SWT_EVAL_ISOLATION='fresh',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1',OMP_NUM_THREADS='1',PYTHONDONTWRITEBYTECODE='1',PYTHONUNBUFFERED='1')
subprocess.run([str(root/'bench_preflight/check.sh')],check=True)
site=root/('brt6-latest' if host=='4x3090' else 'brt6')
envs=Path.home()/('anaconda3' if host=='qmx' else 'miniconda3')/'envs'
workers={'local':(8,10),'qmx':(10,18),'4x3090':(8,14)}[host]
jobs=[]
for ds,w in zip(('tdd','swt'),workers):
 if len(sys.argv)>3 and ds!=sys.argv[3]:continue
 trial=sys.argv[2]
 if trial.startswith("dj") or trial.startswith("retry"):w=min(w,4 if host=="local" else 7)
 run='all725_'+host+'_'+ds+'_'+trial
 dest=here/run
 dest.mkdir()
 data=root/doc['datasets'][ds]
 rows=json.loads(data.read_text())
 assert len(rows)==(449 if ds=='tdd' else 276)
 if len(sys.argv)>4:
  wanted=set(Path(sys.argv[4]).read_text().split())
  rows=[r for r in rows if r['instance_id'] in wanted]
  assert len(rows)==len(wanted)>0
 random.Random(20261220).shuffle(rows)
 pred=[dict(instance_id=r['instance_id'],model_patch=r['test_patch'],model_name_or_path='reference') for r in rows]
 assert all(x['model_patch'] for x in pred)
 (dest/'predictions.json').write_text(json.dumps(pred))
 shutil.copy2(here/'isolation.py',dest/'sitecustomize.py')
 official=site/'evaluation/vendor/swtbench' if ds=='swt' else root/'TDD-Bench-Verified'
 py=envs/'swtbench/bin/python' if ds=='swt' else {'local':envs/'tdd/bin/python','qmx':envs/'tddbench/bin/python','4x3090':root/'.venvs/tddbench/bin/python'}[host]
 for item in (['src','dataset'] if ds=='swt' else ['tddbench']):
  (dest/item).symlink_to(official/item,target_is_directory=True)
 env=dict(os.environ,PYTHONPATH=os.pathsep.join(map(str,[dest,here,root,official,official/'src'])),AUDIT_ID=run,AUDIT_SET=ds,AUDIT_SITE=str(site))
 cmd=[str(py),'-Bu','-m','src.main' if ds=='swt' else 'tddbench.harness.run_evaluation','--dataset_name',str(data),'--predictions_path','predictions.json','--max_workers',str(w),'--run_id',run,'--timeout','1800','--cache_level','instance']
 cmd+=['--filter_swt','--compute_coverage','true'] if ds=='swt' else ['--patch_path','gold']
 if len(sys.argv)>4:cmd+=['--instance_ids',*sorted(wanted)]
 assert py.exists() and official.is_dir()
 with (dest/'cli.log').open('wb') as log:
  p=subprocess.Popen(cmd,cwd=dest,env=env,stdout=log,stderr=subprocess.STDOUT)
 (dest/'job.json').write_text(json.dumps(dict(pid=p.pid,run=run,command=cmd,start=time.time(),count=len(rows),manifest=hashlib.sha256(mp.read_bytes()).hexdigest())))
 jobs.append((dest,p))
 print(run,p.pid,len(rows),flush=True)
while jobs:
 for dest,p in jobs.copy():
  code=p.poll()
  if code is not None:
   (dest/'exit.json').write_text(json.dumps(dict(code=code,end=time.time())))
   jobs.remove((dest,p))
   print(dest.name,code,flush=True)
 time.sleep(4)
