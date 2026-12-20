"""Run from a sibling of SpecGuardBench/data. No expected outcomes passed to generated modules."""
import json,os,sys,subprocess as sp,concurrent.futures as cf
from pathlib import Path
os.environ.pop('DOCKER_CONTEXT',None);os.environ['DOCKER_HOST']='unix:///run/mutate-docker.sock'
assert sp.check_output(['docker','info','--format','{{.DockerRootDir}}'],text=True).strip()=='/root/lby-docker'
image='sha256:6d4e96aa005ff35925cd2d374fa12c71cd025d789b3b298b903107b08325f307'
wrapper="""import json,subprocess as sp,sys,os
d=json.load(sys.stdin)
assert sp.check_output(['git','rev-parse','HEAD'],text=True).strip()=='e1dcaf9e68fc89731b45235e53245447edf35084'
def apply(p,rev=False):
 sp.run(['git','apply']+(['-R'] if rev else [])+['-'],input=p,text=True,check=True)
for p in d['start']:apply(p)
for k,p in d['variants'].items():
 if p:apply(p)
 src='import pydantic\\nassert pydantic.__file__.startswith("/root/my_repo/")\\n'+d['code']
 result=sp.check_output([sys.executable,'-B','-c',src],input=json.dumps(d['pool']),text=True,timeout=300)
 print(json.dumps([k,json.loads(result)]),flush=True)
 if p:apply(p,True)
"""
rows=list(map(json.loads,open('../data/full_set.jsonl')))
data=json.load(open('SG_isolated.json'))
def run(part):
 g=[r for r in rows if r['instance_id'].startswith('pydantic__') and r['instance_id'].split('.')[2]==part]
 assert len(set((r['mask_patch'],r['gold_patch']) for r in g))==1
 pool={k:v for k,v in data.items() if k.rsplit('_',1)[0]==part}
 variants={'gold':'',**{r['spec']['spec_id']:r['mutant_patch'] for r in g}}
 assert 0<len(pool)<=len(g)==len(variants)-1
 packet=dict(start=[g[0]['mask_patch'],g[0]['gold_patch']],code=('worker='+repr(Path('inside.py').read_text())+'\n'+Path('solo.py').read_text()),variants=variants,pool=pool)
 cmd=['docker','run','-i','--network','none','--rm','--pull=never','--cap-drop=ALL','--security-opt=no-new-privileges','--cpus=2','--memory=3g','--pids-limit=128','-w','/root/my_repo','--entrypoint','/opt/miniconda3/envs/testbed/bin/python',image,'-B','-c',wrapper]
 raw=sp.check_output(cmd,input=json.dumps(packet),text=True,timeout=1800)
 for l in raw.splitlines():
  state,res=json.loads(l)
  print(json.dumps([part,state,res]),flush=True)
with cf.ThreadPoolExecutor(2) as pool:list(pool.map(run,sorted(set(k.rsplit('_',1)[0] for k in data))))
