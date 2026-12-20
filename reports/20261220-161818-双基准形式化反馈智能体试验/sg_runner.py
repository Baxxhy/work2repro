"""Execute only after suite selection is frozen. One disposable offline container per instance."""
from pathlib import Path
import subprocess as sp,os,sys,json,hashlib
P=Path
os.environ.pop('DOCKER_CONTEXT',None);os.environ['DOCKER_HOST']='unix:///run/mutate-docker.sock'
assert sp.check_output(['docker','info','--format','{{.DockerRootDir}}'],text=True).strip()=='/root/lby-docker'
image='sha256:6d4e96aa005ff35925cd2d374fa12c71cd025d789b3b298b903107b08325f307'
inside="""import json,subprocess as sp,sys,os
d=json.load(sys.stdin)
assert sp.check_output(['git','rev-parse','HEAD'],text=True).strip()=='e1dcaf9e68fc89731b45235e53245447edf35084'
def apply(p,rev=False):
 sp.run(['git','apply']+(['-R'] if rev else [])+['-'],input=p,text=True,check=True)
for p in d['start']:apply(p)
for k,p in d['variants'].items():
 if p:apply(p)
 src=d['code']+'\\nimport pydantic\\nassert pydantic.__file__.startswith("/root/my_repo/")\\nprint(json.dumps(evaluate(json.load(sys.stdin))))'
 result=sp.check_output([sys.executable,'-B','-c',src],input=json.dumps(d['pool']),text=True)
 print(json.dumps([k,json.loads(result)]),flush=True)
 if p:apply(p,True)
"""
rows=list(map(json.loads,open('../data/full_set.jsonl')))
contracts=json.load(open('sg_pool.json'))
for part in ['test_deprecated_fields','test_pipeline']:
 g=[r for r in rows if r['instance_id'].startswith('pydantic__') and r['instance_id'].split('.')[2]==part]
 assert len(set((r['mask_patch'],r['gold_patch']) for r in g))==1
 ids={r['spec']['spec_id'] for r in g}
 pool={k:a for k,a in contracts.items() if k in ids and ((k in ('S12','S38'))==(part=='test_pipeline'))}
 assert len(pool)==(6 if part=='test_deprecated_fields' else 2)
 variants={'gold':'',**{r['spec']['spec_id']:r['mutant_patch'] for r in g}}
 data=dict(start=[g[0]['mask_patch'],g[0]['gold_patch']],code=P('sg_tests.py').read_text(),variants=variants,pool=pool)
 cmd=['docker','run','-i','--network','none','--rm','--pull=never','--cap-drop=ALL','--security-opt=no-new-privileges','--cpus=2','--memory=3g','--pids-limit=128','-w','/root/my_repo','--entrypoint','/opt/miniconda3/envs/testbed/bin/python',image,'-B','-c',inside]
 raw=sp.check_output(cmd,input=json.dumps(data),text=True,timeout=1200)
 for l in raw.splitlines():
  state,results=json.loads(l)
  print(json.dumps([part,state,results]),flush=True)
