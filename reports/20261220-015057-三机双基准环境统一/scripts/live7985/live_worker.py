import os,sys,json,time,fcntl,shlex,re,hashlib
if not __debug__:raise RuntimeError('Checks require assertions')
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
lock=open('live7985.lock','a')
fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
sys.path.insert(0,str(root/'bench_preflight'))
from bench_preflight import check
mp=root/'bench_preflight/bench_manifest.json'
manifest=json.loads(mp.read_text())
assert manifest['host']==host
summary=check(mp)
print(json.dumps(summary),file=sys.stderr,flush=True)
assert summary['checked']==725 and not summary['issues']
assert sys.argv[2].isalnum()
log=Path('runs')/sys.argv[2]
log.mkdir(parents=True,exist_ok=False)
def run(k):
 ds,i=k
 r=manifest['cases'][ds][i]
 x=next(row for row in json.loads((root/manifest['datasets'][ds]).read_text()) if row['instance_id']==i)
 assert all(hashlib.sha256(x[field].encode()).hexdigest()==digest for field,digest in r['hashes'].items())
 f=log/'result.json'
 out=dict(ds=ds,id=i,host=host,run=sys.argv[2],preflight=summary,manifest_sha256=hashlib.sha256(mp.read_bytes()).hexdigest(),hashes=r['hashes'],tag=r['tag'],start=time.time(),status='error')
 c=None
 try:
  image=api.images.get(r['tag'])
  out['image']=image.id
  assert image.id==r['image']
  c=api.containers.create(image.id,entrypoint=['/bin/bash','-c'],command=['sleep 1800'],network_mode='none',labels={'bench_check':'20261220-015057'},working_dir='/testbed',environment={'LC_ALL':'C.UTF-8','LANG':'C.UTF-8','PYTHONIOENCODING':'utf-8','OPENBLAS_NUM_THREADS':'1','OMP_NUM_THREADS':'1','MKL_NUM_THREADS':'1','PYTHONDONTWRITEBYTECODE':'1','MPLBACKEND':'Agg'})
  c.start()
  def check(name,cmd):
   a,b=c.exec_run(['bash','-c','source /opt/miniconda3/bin/activate testbed && cd /testbed && '+cmd])
   out[name]=[a,b.decode(errors='replace')[-1100:]]
   return a==0
  sys.path.insert(0,str(root/"brt6/runtime"))
  from bench_pinned import ensure_cached_dependencies
  out['dependencies']=ensure_cached_dependencies(c,repo=x['repo'],instance_id=i)
  if not check('base','git rev-parse HEAD') or out['base'][1].strip()!=x['base_commit']:raise ValueError('base mismatch')
  import io,tarfile
  for field in ('test_patch','patch'):
   patch=x[field]
   buf=io.BytesIO()
   with tarfile.open(fileobj=buf,mode='w') as tar:
    file=tarfile.TarInfo(field);blob=patch.encode();file.size=len(blob);tar.addfile(file,io.BytesIO(blob))
   assert c.put_archive('/tmp',buf.getvalue())
  assert check('apply_test','git apply /tmp/test_patch')
  args=['python','-m','pytest','-vv','-rA','--tb=short','-p','no:cacheprovider','tests/test_build_linkcheck.py','-k','test_anchors_ignored or test_defaults or test_defaults_json']
  print(c.id,flush=True)
  assert input()=='ready'
  args=['env','HTTP_PROXY=http://127.0.0.1:18573','HTTPS_PROXY=http://127.0.0.1:18573','NO_PROXY=localhost,127.0.0.1',*args]
  out['command']=args
  for stage in ['before','after']:
   if stage=='after' and not check('apply_fix','git apply /tmp/patch'):raise ValueError('fix patch')
   rc,b=c.exec_run(['bash','-c','source /opt/miniconda3/bin/activate testbed && cd /testbed && timeout -k 10s 420s '+shlex.join(args)])
   import gzip
   with gzip.open(log/(ds+'_'+i+'.'+stage+'.gz'),'wb') as z:z.write(b)
   raw=re.sub(rb'\x1b\[[0-9;]*m',b'',b).decode(errors='replace')
   names=re.findall(r'(?m)^(FAILED|PASSED) tests/test_build_linkcheck\.py::(\w+)',raw)
   out[stage]=dict(exit=rc,sha256=hashlib.sha256(b).hexdigest(),tests={name:status for status,name in names})
   expected={'test_defaults':'PASSED','test_defaults_json':'PASSED','test_anchors_ignored':'PASSED'}
   if stage=='before':
    expected.update(test_defaults='FAILED',test_anchors_ignored='FAILED')
    assert '[local] path/to/notfound' in raw
   assert len(names)==3 and out[stage]['tests']==expected,stage
   assert rc==(1 if stage=='before' else 0)
  for name in ('apply_test','apply_fix','base'):
   assert out.pop(name)[0]==0
  out['status']='target_transition'
 except Exception as e:out['error']=str(e)[:450]
 finally:
  if c is not None:
   try:c.remove(force=True)
   except Exception as e:out['cleanup']=str(e)[:220]
 out['end']=time.time()
 tmp=f.with_suffix('.tmp')
 tmp.write_text(json.dumps(out));tmp.replace(f)
 if 'cleanup' in out or out['status']!='target_transition':
  raise RuntimeError('Check '+str(f))
 print(json.dumps(out,sort_keys=True),flush=True)
run(('tdd','sphinx-doc__sphinx-7985'))
