"""Offline, each side in a fresh container; public project archive, dependency directories read only."""
import json,os,sys,tarfile,re,tempfile,subprocess as sp,concurrent.futures as cf,tomllib,hashlib
from pathlib import Path as P
D=P(__file__).resolve().parent
os.environ.pop('DOCKER_CONTEXT',None);os.environ['DOCKER_HOST']='unix:///run/mutate-docker.sock'
assert sp.check_output(['docker','info','--format','{{.DockerRootDir}}'],text=True).strip()=='/root/lby-docker'
img='sha256:7b6aaa1e68b6b3e367a3748078e123ed19bd7312208b4dd79e1ca401a95f02e6'
os.chdir(D.parent.parent/'benchmarks/testexplora-local')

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
 r=meta_index[k];folder=P(r.get('logs',''))
 conf=folder/'mounts.json'
 if (folder/'settings.json').exists():
  settings=json.loads((folder/'settings.json').read_text())
  for x in settings['paths']:
   assert x.startswith(('/opt/','/app/','/tmp/'))
   paths.append(x)
  opt=settings['options']
  assert len(opt)%2==0
  for a,val in zip(opt[::2],opt[1::2]):
   assert a in ('-v','-e')
   if a=='-v':
    assert val.endswith(':ro') and val.startswith(('/root/lby-docker/','/usr/','/lib/','/etc/fonts:','/root/Baxxhy/work2/benchmarks/testexplora-local/fix4/'))
   if a=='-e' and 'tex_pair_report' in val:continue
   cmd.extend([a,val])
 if (folder/'py310').exists():
  rt=next(P('/root/lby-docker/tex-repair/python').glob('cpython-3.10.*/bin/python3.10')).parent.parent
  cmd+=['-v',str(rt)+':/opt/py:ro','-e','PATH=/opt/py/bin:/usr/local/bin:/usr/bin:/bin']
 if (folder/'expat').exists():cmd+=['-v','/usr/lib/x86_64-linux-gnu/libexpat.so.1.6.11:/opt/libs/libexpat.so.1:ro','-e','LD_LIBRARY_PATH=/opt/libs']
 setup=''
 if (folder/'compile.sh').exists():setup=(folder/'compile.sh').read_text().strip()
 if (folder/'setup_telethon').exists():setup='python setup.py gen tl errors'
 if setup:paths.insert(0,'/tmp/work')
 for path in (json.loads(conf.read_text()) if conf.exists() else ([str(dep)] if dep.is_dir() else [])):
  if not P(path).is_dir():continue
  assert P(path).resolve().is_relative_to('/root/lby-docker')
  dest='/dep'+str(len(paths));cmd+=['-v',path+':'+dest+':ro'];paths.append(dest)
 cmd+=['-e','PYTHONPATH='+':'.join(paths),img,'python','-B','-c',(D/'inside.py').read_text().replace("CHILD_CODE",repr((D/"native.py").read_text()))]
 if setup:
  script=cmd.pop()
  cmd=cmd[:-3]+['sh','-c','mkdir /tmp/work && cp -R /app/. /tmp/work/ && cd /tmp/work && '+setup+' >/tmp/build.log || exit 2; exec python -B -c "$1"','run',script]
 raw=sp.check_output(cmd,input=json.dumps({k:packet}),text=True,timeout=1200)
 return json.loads(raw.strip().splitlines()[-1])[k]
def replay(k):
 i=int(k.split('-')[0]);patch=json.load(open('data.json'))[i]['code_patch'] if '--score' in sys.argv else None
 archive=P('archives')/(str(i)+'.tar.gz')
 with tempfile.TemporaryDirectory(prefix='nl-probe-') as td:
  src=P(td);src.chmod(0o755)
  with tarfile.open(archive) as tar:
   for m in tar:
    if not m.isfile() or m.size>64000000:continue
    m.name=m.name.partition('/')[2]
    if m.name and '.git' not in P(m.name).parts:tar.extract(m,src,filter='data')
  metadata(src)
  if '--score' not in sys.argv and '--headers' not in sys.argv and any(t.get('pure') for t in pool[k].values()):
   from pure import mask_entries
   mask_entries(src,next(iter(pool[k].values()))['entries'])
  if "--headers" in sys.argv:
   from projection import headers
   print(json.dumps(headers(src,pool[k])))
   return
  for side in (('base','head') if patch is not None else ('base',)):
   if side=='head':
    sp.run(['git','apply','--whitespace=nowarn','-'],cwd=src,input=patch.encode(),check=True)
   if '--check' in sys.argv:continue
   o=execute(src,k,pool[k])
   print(json.dumps([k,side,{k:o}]),flush=True)
  if '--check' in sys.argv:print(k,hashlib.sha256(archive.read_bytes()).hexdigest(),hashlib.sha256(patch.encode()).hexdigest(),flush=True)
meta_index={v['task']:v for v in json.load(open('lite517/merged.json'))}

pool=json.load(sys.stdin)
for k in pool:replay(k)
