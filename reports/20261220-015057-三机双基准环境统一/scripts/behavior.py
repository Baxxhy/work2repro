import os,sys,csv,json,subprocess,time,concurrent.futures,fcntl,shlex,re,hashlib
from pathlib import Path
import docker
home=Path.home()
root=home/'Baxxhy/BugReproduce'
host=sys.argv[1]
assert host in ['local','qmx','4x3090']
os.environ.pop('DOCKER_CONTEXT',None)
os.environ['DOCKER_HOST']='unix://'+('/run/user/%d/docker.sock'%os.getuid() if host=='qmx' else '/run/mutate-docker.sock')
api=docker.from_env(timeout=1000)
assert api.info()['DockerRootDir']==(str(home/'.local/share/docker') if host=='qmx' else '/root/lby-docker')
lock=open('behavior.lock','a')
fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
lite={'local':'Lite-local','qmx':'Lite-qmx','4x3090':'Lite-3090'}[host]
tags={('tdd' if r['scope']=='TDD' else 'swt',r['id']):r for r in csv.DictReader(open('matrix.csv')) if r['scope'] in ('TDD',lite)}
data={}
for ds,file in [('swt','brt6/data/official/swt276_official_eval.json'),('tdd','brt6/Tait/data/tdd/official.json' if host=='local' else 'TDD-Bench-Verified/TDD_Bench.json')]:
 for item in json.loads((root/file).read_text()):
  k=(ds,item['instance_id'])
  assert tags[k]['base']==item['base_commit']
  data[k]=item
assert len(data)==len(tags)==725
log=Path('pairs')
log.mkdir(exist_ok=True)
def run(k):
 ds,i=k
 r=tags[k]
 x=data[k]
 f=log/(ds+'_'+i+'.json')
 if f.exists():return
 m=x['repo'].split('/')[-1].replace('scikit-learn','sklearn').replace('requests','requests')
 out=dict(ds=ds,id=i,tag=r['tag'],start=time.time(),status='error')
 c=None
 try:
  image=api.images.get(r['tag'])
  out['image']=image.id
  out['drift']=r[host]!=image.id
  c=api.containers.create(image.id,entrypoint=['/bin/bash','-c'],command=['sleep 1800'],network_mode='none',labels={'bench_check':'20261220-015057'},working_dir='/testbed',environment={'OPENBLAS_NUM_THREADS':'1','OMP_NUM_THREADS':'1','MKL_NUM_THREADS':'1','PYTHONDONTWRITEBYTECODE':'1','MPLBACKEND':'Agg'})
  c.start()
  def check(name,cmd):
   a,b=c.exec_run(['bash','-c','source /opt/miniconda3/bin/activate testbed && cd /testbed && '+cmd])
   out[name]=[a,b.decode(errors='replace')[-1100:]]
   return a==0
  from offline_dependencies import ensure_cached_dependencies
  out['dependencies']=ensure_cached_dependencies(c,repo=x['repo'],instance_id=i)
  if not check('base','git rev-parse HEAD') or out['base'][1].strip()!=x['base_commit']:raise ValueError('base mismatch')
  if m=='pytest' and not check('version',"""python -c 'import pytest;assert int(pytest.__version__.split(".")[0])>=2'"""): raise RuntimeError('pytest SCM version')
  import io,tarfile
  for field in ('test_patch','patch'):
   patch=x[field]
   buf=io.BytesIO()
   with tarfile.open(fileobj=buf,mode='w') as tar:
    file=tarfile.TarInfo(field);blob=patch.encode();file.size=len(blob);tar.addfile(file,io.BytesIO(blob))
   assert c.put_archive('/tmp',buf.getvalue())
  files=re.findall(r'(?m)^\+\+\+ b/(.*\.py)$',x['test_patch'])
  tests=[p for p in files if Path(p).name.startswith(('test','unittest')) or p.endswith('_test.py')] or files
  funcs=sorted(set(re.findall(r'(?m)^\+\s*(?:async )?def (test\w*)\(',x['test_patch'])))
  if m=='django':
   modules=[p.removeprefix('tests/').removesuffix('.py').replace('/','.') for p in tests if p.startswith('tests/')]
   assert modules
   args=['python','./tests/runtests.py','--verbosity','2','--settings=test_sqlite','--parallel','1',*modules]
  elif m=='sympy':args=['./bin/test','-C','--verbose',*tests]
  else:
   args=['python','-m','pytest','-rA','--tb=short','-p','no:cacheprovider',*tests]
   if funcs:args+=['-k',' or '.join(funcs)]
  if not check('apply_test','git apply /tmp/test_patch'):raise ValueError('test patch')
  out['command']=args
  for stage in ['before','after']:
   if stage=='after' and not check('apply_fix','git apply /tmp/patch'):raise ValueError('fix patch')
   rc,b=c.exec_run(['bash','-c','source /opt/miniconda3/bin/activate testbed && cd /testbed && timeout -k 10s 420s '+shlex.join(args)])
   import gzip
   with gzip.open(log/(ds+'_'+i+'.'+stage+'.gz'),'wb') as z:z.write(b)
   out[stage]=[rc,b.decode(errors='replace')[-1200:]]
  out['status']='pair_candidate' if out['before'][0]==1 and out['after'][0]==0 else 'investigate'
 except Exception as e:out['error']=str(e)[:450]
 finally:
  if c is not None:
   try:c.remove(force=True)
   except Exception as e:out['cleanup']=str(e)[:220]
 out['end']=time.time()
 tmp=f.with_suffix('.tmp')
 tmp.write_text(json.dumps(out));tmp.replace(f)
 print(ds,i,out['status'],flush=True)
order=sorted(data,key=lambda k:(k[1] not in ['pytest-dev__pytest-10051','sympy__sympy-14711','django__django-17087','astropy__astropy-12907'],hashlib.sha256(str(k).encode()).hexdigest()))
with concurrent.futures.ThreadPoolExecutor(int(sys.argv[2])) as pool:list(pool.map(run,order))
