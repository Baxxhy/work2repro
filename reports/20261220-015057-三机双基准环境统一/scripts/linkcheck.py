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
lock=open('linkcheck.lock','a')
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
manifest=json.loads(Path('targets.json').read_text())
log=Path('linkcheck')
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
  c=api.containers.create(image.id,entrypoint=['/bin/bash','-c'],command=['sleep 1800'],network_mode='none',labels={'bench_check':'20261220-015057'},working_dir='/testbed',environment={'LC_ALL':'C.UTF-8','LANG':'C.UTF-8','PYTHONIOENCODING':'utf-8','OPENBLAS_NUM_THREADS':'1','OMP_NUM_THREADS':'1','MKL_NUM_THREADS':'1','PYTHONDONTWRITEBYTECODE':'1','MPLBACKEND':'Agg'})
  c.start()
  def check(name,cmd):
   a,b=c.exec_run(['bash','-c','source /opt/miniconda3/bin/activate testbed && cd /testbed && '+cmd])
   out[name]=[a,b.decode(errors='replace')[-1100:]]
   return a==0
  from bench_deps_v3 import ensure_cached_dependencies
  out['dependencies']=ensure_cached_dependencies(c,repo=x['repo'],instance_id=i)
  if m in ('matplotlib','xarray'):check('warm','timeout 300 git status --porcelain -uno')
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
  meta=manifest[ds+'_'+i]
  assert all(hashlib.sha256(x[field].encode()).hexdigest()==digest for field,digest in meta['hashes'].items())
  targets=meta['names']
  if m=='django':
   modules=[p.removeprefix('tests/').removesuffix('.py').replace('/','.') for p in tests if p.startswith('tests/')]
   assert modules
   labels=[]
   for v in targets:
    mat=re.match(r'^(test\w+) \(([a-zA-Z0-9_.]+)\)',v)
    if mat:
     label=mat[2]
     labels.append(label if label.endswith('.'+mat[1]) else label+'.'+mat[1])
   if i=='django__django-11138':
    labels=['timezones.tests.NewDatabaseTests.test_query_convert_timezones','timezones.tests.ForcedTimeZoneDatabaseTests.test_read_datetime','timezones.tests.ForcedTimeZoneDatabaseTests.test_write_datetime']
   if i=='django__django-15037':
    labels=['inspectdb.tests.InspectDBTestCase.test_foreign_key_to_field']
   args=['python','./tests/runtests.py','--verbosity','2','--settings=test_sqlite','--parallel','1',*(labels if len(labels)==len(targets) and labels else modules)]
  elif m=='sympy':
   args=['./bin/test','-C','--verbose',*tests]
   if targets and all(re.fullmatch('test[a-zA-Z0-9_]+',t) for t in targets):
    args=['python','-c','import sys,sympy;sys.exit(0 if sympy.test(*'+repr(tests)+',verbose=True,kw='+repr(tuple(targets))+',colors=False) else 1)']
  else:
   args=['python','-m','pytest','-vv','-rA','--tb=short','-p','no:cacheprovider']
   if ds=='swt' and targets and all('::' in z and z.split('::')[0] in files for z in targets):
    args+=targets
   else:
    args+=tests
    funcs=[z for z in targets if re.fullmatch(r'test\w*',z)]
    if funcs:args+=['-k',' or '.join(funcs)]
  if not check('apply_test','git apply /tmp/test_patch'):raise ValueError('test patch')
  if i in ('psf__requests-1766','psf__requests-2317'):
   code=Path('local_http.py').read_text()
   c.exec_run(['bash','-c','source /opt/miniconda3/bin/activate testbed && exec python -c '+shlex.quote(code)],detach=True)
   if not check('loopback',"python -c 'import time,urllib.request;time.sleep(1);print(urllib.request.urlopen(\"http://127.0.0.1:18766/get\").status)'"):raise RuntimeError('loopback')
   args=['env','HTTPBIN_URL=http://127.0.0.1:18766/',*args]
  if i=='sphinx-doc__sphinx-7985':
   # Independent reproduction of local-file checking. No external site is emulated.
   script=r"""from pathlib import Path
import subprocess,sys,tempfile
with tempfile.TemporaryDirectory() as tmp:
 d=Path(tmp)
 (d/'src').mkdir()
 (d/'src/conf.py').write_text("project='offline'\nmaster_doc='index'\n")
 (d/'src/index.rst').write_text("Local files\n===========\n\n* `Existing <conf.py>`_\n* `Missing <path/to/notfound>`_\n")
 r=subprocess.run([sys.executable,'-m','sphinx','-b','linkcheck',str(d/'src'),str(d/'out')])
 data=(d/'out/output.txt').read_text()
 print('LOCAL_CHECK',r.returncode,repr(data))
 if r.returncode not in (0,1):sys.exit(2)
 sys.exit(0 if '[broken] path/to/notfound' in data and '[broken] conf.py' not in data else 1)
"""
   args=['python','-c',script]
   out['independent']=True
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
select=sys.argv[2:]
assert select
work=[k for k in tags if '_'.join(k) in select]
assert len(work)==len(set(select))
with concurrent.futures.ThreadPoolExecutor(1 if host=="local" else 2) as pool:list(pool.map(run,work))
