import json,os,tarfile,io,subprocess as sp,hashlib
from pathlib import Path as P
os.environ.pop('DOCKER_CONTEXT',None);os.environ['DOCKER_HOST']='unix:///run/mutate-docker.sock'
assert sp.check_output(['docker','info','--format','{{.DockerRootDir}}'],text=True).strip()=='/root/lby-docker'
root=P('/root/lby-docker/specguardbench-transfer')
ms=json.load(open('../.bootstrap/manifests.json'))
chosen=sorted(set(r['image_name'] for r in map(json.loads,open('../native-full291-retry59-1214/merged291/eval_tasks.jsonl')) if r['instance_id'].startswith(('Netflix__','sphinx-doc__','mwaskom__','scikit-learn__','sympy__','pytest-dev__'))))
def current(a):
 return sp.run(['docker','image','inspect',a,'--format','{{.Id}}'],text=True,capture_output=True).stdout.strip()
def key(d):return d['digest'].split(':')[1]
for a in chosen:print(a,sum(z["size"] for z in ms[a]["layers"])//1000000, sum(z["size"] for z in ms[a]["layers"] if not (root/key(z)).exists()))
