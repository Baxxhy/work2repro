"""Offline, each side in a fresh container; public project archive, dependency directories read only."""
import json,os,sys,tarfile,re,tempfile,subprocess as sp,concurrent.futures as cf,tomllib,hashlib
from pathlib import Path as P
D=P(__file__).resolve().parent
os.environ.pop('DOCKER_CONTEXT',None);os.environ['DOCKER_HOST']='unix:///run/mutate-docker.sock'
assert sp.check_output(['docker','info','--format','{{.DockerRootDir}}'],text=True).strip()=='/root/lby-docker'
img='sha256:7b6aaa1e68b6b3e367a3748078e123ed19bd7312208b4dd79e1ca401a95f02e6'
os.chdir(D.parent.parent/'benchmarks/testexplora-local')
data=json.load(open('data.json'))
def metadata(src):
 try:
  py=tomllib.loads((src/'pyproject.toml').read_text())
  info=py.get('project') or py['tool']['poetry']
  project,version=info['name'],info['version']
 except Exception:
  raw=(src/'setup.py').read_text(errors='ignore') if (src/'setup.py').is_file() else ''
  def field(k):
   m=re.search(r"\b"+k+r"""\s*=\s*['"]([a-zA-Z0-9_.+-]+)['"]""",raw)
   return m[1] if m else ''
  project,version=field('name'),field('version')
 if all(isinstance(v,str) and re.fullmatch(r'[a-zA-Z0-9_.+-]+',v) for v in (project,version)):
  md=src/(project.replace('-','_')+'-'+version+'.dist-info')
  md.mkdir(exist_ok=True)
  (md/'METADATA').write_text(f'Metadata-Version: 2.1\nName: {project}\nVersion: {version}\n')
def execute(src,k,packet):
 cmd=['docker','run','-i','--pull=never','--rm','--network','none','--cpus','1','--memory','3g','--pids-limit','128','--cap-drop=ALL','--security-opt','no-new-privileges','--user','65534:65534','--read-only','--tmpfs','/tmp:rw,exec,size=1g','-v',str(src)+':/app:ro','-w','/app','-e','HOME=/tmp']
 paths=['/app','/app/src','/app/lib']
 dep=P('/root/lby-docker/testexplora-local-deps')/k
 conf=P('repair/out')/k/'mounts.json'
 for path in (json.loads(conf.read_text()) if conf.exists() else ([str(dep)] if dep.is_dir() else [])):
  if not P(path).is_dir():continue
  assert P(path).resolve().is_relative_to('/root/lby-docker')
  dest='/dep'+str(len(paths));cmd+=['-v',path+':'+dest+':ro'];paths.append(dest)
 cmd+=['-e','PYTHONPATH='+':'.join(paths),img,'python','-B','-c',(D/'inside.py').read_text()]
 raw=sp.check_output(cmd,input=json.dumps({k:packet}),text=True,timeout=600)
 return json.loads(raw.strip().splitlines()[-1])[k]
def replay(k):
 i=int(k.split('-')[0]);patch=data[i]['code_patch']
 archive=P('archives')/(str(i)+'.tar.gz')
 with tempfile.TemporaryDirectory(prefix='nl-probe-') as td:
  src=P(td);src.chmod(0o755)
  with tarfile.open(archive) as tar:
   for m in tar:
    if not m.isfile() or m.size>64000000:continue
    m.name=m.name.partition('/')[2]
    if m.name and '.git' not in P(m.name).parts:tar.extract(m,src,filter='data')
  metadata(src)
  for side in ('base','head'):
   if side=='head':
    sp.run(['git','apply','--whitespace=nowarn','-'],cwd=src,input=patch.encode(),check=True)
   if '--check' in sys.argv:continue
   o=execute(src,k,pool[k])
   print(json.dumps([k,side,{k:o}]),flush=True)
  if '--check' in sys.argv:print(k,hashlib.sha256(archive.read_bytes()).hexdigest(),hashlib.sha256(patch.encode()).hexdigest(),flush=True)
if '--check' in sys.argv:pool={r['key']:None for r in map(json.loads,open(D/'.inputs')) if r['key'].endswith('000')}
else:pool=json.load(open(D/'TE_probes.json'))
with cf.ThreadPoolExecutor(7) as workers:list(workers.map(replay,pool))
