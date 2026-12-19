import os,sys,csv,json,subprocess,time,concurrent.futures,fcntl,shlex,re,hashlib
from pathlib import Path
import docker
home=Path.home()
root=home/'Baxxhy/BugReproduce'
host=sys.argv[1]
assert host in ['local','qmx','4x3090']
os.environ.pop('DOCKER_CONTEXT',None)
os.environ['DOCKER_HOST']='unix://'+('/run/user/%d/docker.sock'%os.getuid() if host=='qmx' else '/run/mutate-docker.sock')
api=docker.from_env(timeout=300)
assert api.info()['DockerRootDir']==(str(home/'.local/share/docker') if host=='qmx' else '/root/lby-docker')
lock=open('verify.lock','a')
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
log=Path('checks')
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
  ok=check('base','git rev-parse HEAD') and out['base'][1].strip().endswith(x['base_commit'])
  check('history','git rev-parse --verify HEAD^')
  ok=check('import','timeout 150 python -c '+shlex.quote('import sys,'+m+' as p;print(sys.version,p.__file__,getattr(p,"__version__",""))')) and ok
  if m=='pytest':ok=check('version',"""python -c 'import pytest;assert int(pytest.__version__.split(".")[0])>=2'""") and ok
  if m=='sphinx':ok=check('roman',"python -c 'import roman'") and ok
  if i=='django__django-17087':ok=check('db',"python -c 'import psycopg2'") and ok
  for field in ('test_patch','patch'):
   patch=x[field]
   if patch:
    import tarfile,io
    buf=io.BytesIO()
    with tarfile.open(fileobj=buf,mode='w') as tar:
     file=tarfile.TarInfo(field);blob=patch.encode();file.size=len(blob);tar.addfile(file,io.BytesIO(blob))
    assert c.put_archive('/tmp',buf.getvalue())
    ok=check(field,'git apply --check /tmp/'+field) and ok
  out['status']='ready' if ok else 'investigate'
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
