import os,subprocess as sp,sys,json,time,concurrent.futures as cf
from pathlib import Path as P
os.environ.pop('DOCKER_CONTEXT',None)
os.environ['DOCKER_HOST']='unix:///run/mutate-docker.sock'
assert sp.check_output(['docker','info','--format','{{.DockerRootDir}}'],text=True).strip()=='/root/lby-docker'
base=P('../native-full291-retry59-1214/merged291')
images={v['instance_id']:v['image_name'] for v in map(json.loads,open(base/'eval_tasks.jsonl'))}
def read(f):return json.loads(P(f).read_text())
def run(i,payload,script):
 name=images[i]
 img=sp.check_output(['docker','image','inspect',name,'--format','{{.Id}}'],text=True).strip()
 assert img==read('../.bootstrap/manifests.json')[name]['config']['digest']
 cmd=['docker','run','-i','--network','none','--read-only','--tmpfs','/tmp:rw,exec,size=3g','--rm','--pull=never','--cap-drop=ALL','--security-opt=no-new-privileges','--cpus=2','--memory=5g','--pids-limit=256','-w','/root/my_repo','--entrypoint','/opt/miniconda3/envs/testbed/bin/python',img,'-B','-c',script]
 p=sp.run(cmd,input=json.dumps(dict(payload,commit=i.split('.')[1])),text=True,capture_output=True,timeout=1800)
 if p.returncode:raise ValueError(name,p.stderr[-650:])
 return json.loads(p.stdout.strip().splitlines()[-1])
init="""import sys,json,subprocess as sp
d=json.load(sys.stdin)
assert sp.check_output(['git','rev-parse','HEAD'],text=True).strip().startswith(d['commit'])
"""
