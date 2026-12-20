import fcntl
lock=open(".images.lock","a")
fcntl.flock(lock,fcntl.LOCK_EX)
import json,os,tarfile,io,subprocess as sp,hashlib
from pathlib import Path as P
os.environ.pop('DOCKER_CONTEXT',None);os.environ['DOCKER_HOST']='unix:///run/mutate-docker.sock'
assert sp.check_output(['docker','info','--format','{{.DockerRootDir}}'],text=True).strip()=='/root/lby-docker'
root=P('/root/lby-docker/specguardbench-transfer')
ms=json.load(open('../.bootstrap/manifests.json'))
chosen=sorted(set(r['image_name'] for r in map(json.loads,open('../native-full291-retry59-1214/merged291/eval_tasks.jsonl')) if r['instance_id'].startswith(('astropy__','matplotlib__','python__','pytest-dev__','scikit-learn__','sphinx-doc__','sympy__'))))
def current(a):
 return sp.run(['docker','image','inspect',a,'--format','{{.Id}}'],text=True,capture_output=True).stdout.strip()
def key(d):return d['digest'].split(':')[1]
for a in chosen:
 m=ms[a];missing=[key(z) for z in [m['config']]+m['layers'] if not (root/key(z)).is_file() or (root/key(z)).stat().st_size!=z['size']]
 print(a,current(a),'missing',missing,flush=True)
for a in chosen:
 m=ms[a];cfg=key(m['config']);layers=[key(z) for z in m['layers']]
 if current(a):
  assert current(a)=='sha256:'+cfg
  continue
 if not all((root/z).is_file() for z in [cfg]+layers):continue
 info=json.dumps([dict(Config=cfg,Layers=layers,RepoTags=[a+':latest'])]).encode()
 print('loading',a,flush=True)
 with sp.Popen(['docker','load','--quiet'],stdin=sp.PIPE) as proc:
  with tarfile.open(mode='w|',fileobj=proc.stdin,bufsize=1024*1024) as tar:
   item=tarfile.TarInfo('manifest.json');item.size=len(info);tar.addfile(item,io.BytesIO(info))
   for fn in dict.fromkeys([cfg]+layers):tar.add(root/fn,arcname=fn)
  proc.stdin.close()
  assert proc.wait()==0
 assert current(a)=='sha256:'+cfg;print('verified',a,flush=True)
