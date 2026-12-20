"""Run from work2 root. Only the three selected public tasks and archived image are used."""
import sys,os,csv,subprocess,tempfile,shutil,json,hashlib,ast
from pathlib import Path as P
D=P(__file__).resolve().parent
os.environ.pop('DOCKER_CONTEXT',None)
os.environ['DOCKER_HOST']='unix:///run/mutate-docker.sock'
os.chdir('benchmarks/testexplora-local')
sys.path.insert(0,str(P.cwd()))
assert subprocess.check_output(['docker','info','--format','{{.DockerRootDir}}'],text=True).strip()=='/root/lby-docker'
import score
img=subprocess.check_output(['docker','image','inspect',score.img,'--format','{{.Id}}'],text=True).strip()
print('image',img,flush=True)
assert img=='sha256:7b6aaa1e68b6b3e367a3748078e123ed19bd7312208b4dd79e1ca401a95f02e6'
X={a['task']:a for a in json.load(open('lite517/merged.json'))}
def original(k):
 r=X[k];p=P(r['logs'])/'test_generated.py'
 assert hashlib.sha256(p.read_bytes()).hexdigest()==r['test_sha']
 return p.read_text()
def filtered(src):
 tree=ast.parse(src)
 tree.body=[n for n in tree.body if not (isinstance(n,ast.FunctionDef) and any(isinstance(a,ast.Call) and ast.unparse(a.func)=='pytest.raises' for a in ast.walk(n)))]
 return ast.unparse(tree)
plans=[
('0111-000','原套件',original('0111-000')),
('0111-000','隔离异常函数',filtered(original('0111-000'))),
('0111-000','构建信息与判据',"""
from nodeenv import parse_version
import pytest
@pytest.mark.parametrize("value",["2.4.5","2.4.5+beta"])
@pytest.mark.parametrize("strong",[False,True])
def test_pair(value,strong):
    try:
        obj=parse_version(value)
    except ValueError:
        obj=None
    if strong:
        assert obj==(2,4,5)
    else:
        assert obj is None or isinstance(obj,tuple)
"""),
('0256-000','字母数字与判据',"""
from googlemaps.maps import StaticMapMarker
import pytest
@pytest.mark.parametrize("value",["A","Z","0","9"])
@pytest.mark.parametrize("strong",[False,True])
def test_pair(value,strong):
    try:
        obj=StaticMapMarker(locations=["1,2"],label=value)
    except ValueError:
        obj=None
    if strong:
        assert obj is not None and f"label:{value}" in obj.params
    else:
        assert obj is None or isinstance(obj,StaticMapMarker)
"""),
('0564-000','符号与判据',"""
from mla.neuralnet.activations import softplus
import pytest,numpy as np
@pytest.mark.parametrize("value",[0.0,-1000.0,1000.0])
@pytest.mark.parametrize("strong",[False,True])
def test_pair(value,strong):
    obj=softplus(value)
    if strong:
        assert np.isfinite(obj)
    else:
        assert np.isscalar(obj)
""")]
import tarfile,re
for k in ['0689-000','1231-000','1474-000','1119-000','0527-002']:
 plans.extend([(k,'原套件',original(k)),(k,'隔离异常函数',filtered(original(k)))])
def inside():
 import os,sys,tarfile,tempfile,json,subprocess,xml.etree.ElementTree as ET
 from pathlib import Path as P
 index=json.loads(P('/data/meta.json').read_text())
 for k,(file,paths,tests) in index.items():
  with tempfile.TemporaryDirectory() as name:
   d=P(name)
   with tarfile.open('/data/'+k+'.tgz') as tar:
    for m in tar:
     if not m.isfile() or m.size>64000000:continue
     m.name=m.name.partition('/')[2]
     if m.name and '.git' not in P(m.name).parts:tar.extract(m,d,filter='data')
   if k=='1119-000':
    import tomllib
    meta=tomllib.loads((d/'pyproject.toml').read_text())
    project=meta.get('project') or meta['tool']['poetry']
    lib=project['name'];version=project.get('version')
    if version:
     folder=d/(lib.replace('-','_')+'-'+version+'.dist-info')
     folder.mkdir(exist_ok=True)
     (folder/'METADATA').write_text(f'Metadata-Version: 2.1\nName: {lib}\nVersion: {version}\n')
   env=dict(os.environ,PYTHONPATH=':'.join([name,name+'/src',name+'/lib']+paths),HOME=name,PYTHONDONTWRITEBYTECODE='1')
   for side in ('base','head'):
    if side=='head':(d/file).write_bytes(P('/data/'+k+'.fixed').read_bytes())
    for i in tests:
     (d/'_tex_test.py').write_bytes(P('/data/'+str(i)+'.py').read_bytes())
     xml=d/('result'+str(i)+side+'.xml')
     a=subprocess.run([sys.executable,'-m','pytest','--noconftest','-c','/dev/null','-p','no:cacheprovider','--tb=short','-q','--junitxml='+str(xml),'_tex_test.py'],cwd=name,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=100)
     if a.returncode not in (0,1):
      print('BLOCK',k,side,i,[l[:150] for l in a.stdout.decode(errors='replace').splitlines() if l.startswith('E ')][:2],flush=True)
      continue
     result={}
     for t in ET.parse(xml).iter('testcase'):
      key=t.get('classname','')+'::'+t.get('name')
      result[key]='error' if t.find('error') is not None else 'skip' if t.find('skipped') is not None else 'fail' if t.find('failure') is not None else 'pass'
     print('RESULT',json.dumps([i,side,result]),flush=True)
import inspect
with tempfile.TemporaryDirectory(prefix='batchtri-') as work:
 d=P(work);d.chmod(0o755)
 meta={};vols={}
 for i,(k,label,src) in enumerate(plans):
  (d/f'{i}.py').write_text(src)
  if k in meta:
   meta[k][2].append(i);continue
  idx=int(k[:4]);patch=score.rows[idx]['code_patch']
  file,=re.findall(r'^\+\+\+ b/(.+)$',patch,re.M)
  assert re.fullmatch(r'[A-Za-z0-9_./-]+',file) and '..' not in P(file).parts and not P(file).is_absolute()
  archive=d/(k+'.tgz');shutil.copyfile(f'archives/{idx}.tar.gz',archive)
  with tarfile.open(archive) as tar:
   item,=[m for m in tar if m.name.partition('/')[2]==file and m.isfile()]
   raw=tar.extractfile(item).read()
  with tempfile.TemporaryDirectory() as tmp:
   f=P(tmp)/file;f.parent.mkdir(exist_ok=True,parents=True);f.write_bytes(raw);f.chmod(0o755 if item.mode&0o111 else 0o644)
   subprocess.run(['git','apply','--whitespace=nowarn','-'],cwd=tmp,input=patch.encode(),check=True)
   (d/(k+'.fixed')).write_bytes(f.read_bytes())
  mounts=P(X[k]['logs'])/'mounts.json';paths=[]
  for path in json.loads(mounts.read_text()) if mounts.exists() else (['/root/lby-docker/testexplora-local-deps/0256-000'] if k=='0256-000' else []):
   assert P(path).resolve().is_relative_to('/root/lby-docker')
   if P(path).is_dir():paths.append(vols.setdefault(path,'/dep'+str(len(vols))))
  meta[k]=[file,paths,[i]]
 (d/'meta.json').write_text(json.dumps(meta))
 (d/'runner.py').write_text(inspect.getsource(inside)+'\ninside()\n')
 cmd=['docker','run','--pull=never','--rm','--network','none','--cpus','1','--memory','3g','--pids-limit','128','--cap-drop=ALL','--security-opt','no-new-privileges','--user','65534:65534','--read-only','--tmpfs','/tmp:rw,exec,size=1g','-v',str(d)+':/data:ro']
 for path,dest in vols.items():cmd+=['-v',path+':'+dest+':ro']
 cmd+=[img,'python','/data/runner.py']
 results={}
 with subprocess.Popen(cmd,stdout=subprocess.PIPE,text=True) as proc:
  for line in proc.stdout:
   if line.startswith('RESULT '):
    i,side,o=json.loads(line[7:]);results[i,side]=o
    print(i,side,len(o),flush=True)
   elif line.startswith('BLOCK '):print(line.strip(),flush=True)
  assert proc.wait()==0
rows=[]
for i,(k,label,src) in enumerate(plans):
 if not all((i,q) in results for q in ['base','head']):continue
 b,h=results[i,'base'],results[i,'head'];assert b and b.keys()==h.keys()
 if label in ('原套件','隔离异常函数'):
  expected={t for t in X[k]['score']['base'] if label=='原套件' or t.split('[',1)[0] in {a['fn'] for a in csv.DictReader((D/'逐函数-12-20.csv').open()) if a['task']==k and a['raises']!='1'}}
  same=set(b)==expected and all(results[i,q][t]==X[k]['score'][q][t] for t in b for q in ('head','base'))
 else:same=''
 print(k,label,len(b),sum(v=='pass' for v in h.values()),sum(b[t]=='fail' and v=='pass' for t,v in h.items()),same)
 for t in sorted(b):rows.append([k,label,t,b[t],h[t],same])
with (D/'逐用例干预-12-20.csv').open('w') as f:
 w=csv.writer(f,lineterminator='\n');w.writerow(['task','group','case','base','head','match']);w.writerows(rows)
