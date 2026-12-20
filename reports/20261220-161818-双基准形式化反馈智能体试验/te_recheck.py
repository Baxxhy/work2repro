"""Isolated historical base and head replay. JUnit failures include non-assertion exceptions, reported separately."""
import os,tarfile,shutil,subprocess as sp,sys,json,re,tempfile,inspect,csv,hashlib
from pathlib import Path as P
D=P(__file__).resolve().parent
os.environ.pop('DOCKER_CONTEXT',None);os.environ['DOCKER_HOST']='unix:///run/mutate-docker.sock'
assert sp.check_output(['docker','info','--format','{{.DockerRootDir}}'],text=True).strip()=='/root/lby-docker'
img='sha256:7b6aaa1e68b6b3e367a3748078e123ed19bd7312208b4dd79e1ca401a95f02e6'
for line in (D/'冻结摘要-12-20.txt').read_text().splitlines()[1:]:
 digest,fn=line.split();assert hashlib.sha256((D/fn).read_bytes()).hexdigest()==digest
os.chdir(D.parent.parent/'benchmarks/testexplora-local')
contracts=json.loads((D/'约束与输入-12-20.json').read_text())
specs={k:r for k,r in contracts.items() if k.isnumeric()}
assert len(specs)==8
data=json.load(open('data.json'))
def inside():
 import sys,os,tarfile,subprocess as sp,tempfile,json,xml.etree.ElementTree as ET
 from pathlib import Path as P
 for k,(paths,files) in json.load(open('/data/meta.json')).items():
  with tempfile.TemporaryDirectory() as name:
   d=P(name)
   with tarfile.open('/data/'+k+'.tgz') as tar:
    for m in tar:
     if not m.isfile() or m.size>64000000:continue
     m.name=m.name.partition('/')[2]
     if m.name and '.git' not in P(m.name).parts:tar.extract(m,d,filter='data')
   env=dict(os.environ,PYTHONPATH=':'.join([name,name+'/src',name+'/lib']+paths),HOME=name,PYTHONDONTWRITEBYTECODE='1')
   (d/'_probe.py').write_bytes(P('/data/'+k+'.py').read_bytes())
   for side in ('base','head'):
    if side=='head':
     for ix,f in enumerate(files):
      (d/f).write_bytes(P('/data/'+k+'.'+str(ix)).read_bytes())
    xml=d/(side+'.xml')
    a=sp.run([sys.executable,'-m','pytest','--noconftest','-c','/dev/null','-p','no:cacheprovider','--tb=short','-q','--junitxml='+str(xml),'_probe.py'],cwd=name,env=env,stdout=sp.PIPE,stderr=sp.STDOUT,timeout=180)
    if a.returncode not in (0,1):
     print('BLOCK',k,side,[l[:125] for l in a.stdout.decode(errors='replace').splitlines() if l.startswith('E ')][:3],flush=True);continue
    res={}
    for t in ET.parse(xml).iter('testcase'):
     i=t.get('name').split('[')[1][:-1]
     if t.find('failure') is None:
      status='pass' if t.find('error') is None and t.find('skipped') is None else 'unscored'
     else:
      msg=t.find('failure').get('message','')
      if not msg.startswith(('assert ', 'AssertionError')) and i in ('0','5'):print('DIAG',k,side,i,msg.splitlines()[0][:140],flush=True)
      status='fail' if msg.startswith(('assert ','AssertionError','assert\n')) else 'error/'+msg.split(':')[0][:45]
     res[i]=status
    print('RESULT',json.dumps([k,side,[res[str(j)] for j in range(8)]]),flush=True)
with tempfile.TemporaryDirectory(prefix='pair-eval-') as tmp:
 d=P(tmp);d.chmod(0o755);meta={};vols={}
 for k,r in specs.items():
  archive=d/(k+'.tgz');shutil.copyfile('archives/'+str(int(k))+'.tar.gz',archive)
  patch=data[int(k)]['code_patch']
  files=re.findall(r'^\+\+\+ b/(.+)$',patch,re.M)
  assert files and all(re.fullmatch(r'[A-Za-z0-9_./-]+',f) and '..' not in P(f).parts and not P(f).is_absolute() for f in files)
  with tempfile.TemporaryDirectory() as temp:
   with tarfile.open(archive) as tar:
    for m in tar:
     rel=m.name.partition('/')[2]
     if m.isfile() and rel in files:
      f=P(temp)/rel;f.parent.mkdir(exist_ok=True,parents=True)
      f.write_bytes(tar.extractfile(m).read());f.chmod(0o755 if m.mode&0o111 else 0o644)
   sp.run(['git','apply','--whitespace=nowarn','-'],cwd=temp,input=patch.encode(),check=True)
   for ix,f in enumerate(files):(d/(k+'.'+str(ix))).write_bytes((P(temp)/f).read_bytes())
  src=(D/'te_checked.py').read_text()+'\nimport pytest\n@pytest.mark.parametrize("idx",range(8))\ndef test_spec(idx):run('+repr(k)+','+repr(r['pool'])+'[idx])\n'
  (d/(k+'.py')).write_text(src)
  paths=[]
  dep=P('/root/lby-docker/testexplora-local-deps')/(k+'-000')
  conf=P('repair/out')/(k+'-000')/'mounts.json'
  for path in (json.loads(conf.read_text()) if k in ('0095','0472') else ([str(dep)] if dep.is_dir() else [])):
   assert P(path).resolve().is_relative_to('/root/lby-docker') and P(path).is_dir()
   paths.append(vols.setdefault(path,'/dep'+str(len(vols))))
  meta[k]=[paths,files]
 (d/'meta.json').write_text(json.dumps(meta))
 (d/'runner.py').write_text(inspect.getsource(inside)+'\ninside()\n')
 cmd=['docker','run','--pull=never','--rm','--network','none','--cpus','1','--memory','3g','--pids-limit','128','--cap-drop=ALL','--security-opt','no-new-privileges','--user','65534:65534','--read-only','--tmpfs','/tmp:rw,exec,size=1g','-v',str(d)+':/data:ro']
 for path,dest in vols.items():cmd+=['-v',path+':'+dest+':ro']
 cmd+=[img,'python','/data/runner.py']
 results={}
 with sp.Popen(cmd,stdout=sp.PIPE,text=True) as proc:
  for line in proc.stdout:
   if line.startswith('RESULT '):
    k,side,o=json.loads(line[7:]);results.setdefault(k,{})[side]=o
    print(k,side,o,flush=True)
   elif line.startswith(('BLOCK ','DIAG ')):print(line.strip(),flush=True)
  assert proc.wait()==0
 assert len(results)==8 and all(len(a)==2 for a in results.values())
 (D/'TE复验-12-20.json').write_text(json.dumps(results,indent=1)+'\n')
