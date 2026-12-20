import json,subprocess as sp,sys,os,hashlib,concurrent.futures as cf
from pathlib import Path
os.environ.pop('DOCKER_CONTEXT',None);os.environ['DOCKER_HOST']='unix:///run/mutate-docker.sock'
assert sp.check_output(['docker','info','--format','{{.DockerRootDir}}'],text=True).strip()=='/root/lby-docker'
image='sha256:6d4e96aa005ff35925cd2d374fa12c71cd025d789b3b298b903107b08325f307'
def get(path):return json.loads(Path(path).read_text())
tasks=get('需求-12-20.json')
masks={}
for l in open('../data/full_set.jsonl'):
 r=json.loads(l);ident=r['instance_id']
 if ident.startswith('pydantic__') and ident.split('.')[2] in {k.rsplit('_',1)[0] for k in tasks}:
  assert masks.setdefault(ident.split('.')[2],r['mask_patch'])==r['mask_patch']
del r,l
def container(packet,script):
 cmd=['docker','run','-i','--network','none','--rm','--pull=never','--cap-drop=ALL','--security-opt=no-new-privileges','--cpus=2','--memory=3g','--pids-limit=128','-w','/root/my_repo','--entrypoint','/opt/miniconda3/envs/testbed/bin/python',image,'-B','-c',script]
 return json.loads(sp.check_output(cmd,input=json.dumps(packet),text=True,timeout=600).strip().splitlines()[-1])
init="""import json,subprocess as sp,sys,os,ast,hashlib,inspect
from pathlib import Path
d=json.load(sys.stdin)
assert sp.check_output(['git','rev-parse','HEAD'],text=True).strip()=='e1dcaf9e68fc89731b45235e53245447edf35084'
sp.run(['git','apply','--whitespace=nowarn','-'],input=d['mask'],text=True,check=True)
"""
meta=init+"""
out={};files=[l[6:] for l in d['mask'].splitlines() if l.startswith('+++ b/')]
for f in files:
 t=Path(f).read_text()
 nodes=[]
 for n in ast.walk(ast.parse(t)):
  if not isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef)):continue
  b=n.body[-1]
  if isinstance(b,(ast.Raise,ast.Pass)) or (isinstance(b,ast.Expr) and isinstance(b.value,ast.Constant) and b.value.value==Ellipsis):
   if len(n.body)<=2:nodes.append([n.name,n.lineno,ast.unparse(b)[:65]])
 out[f]=nodes
try:
 import pydantic
 from pydantic.experimental import pipeline,arguments_schema
 sig={}
 for x in [pydantic.computed_field,arguments_schema.generate_arguments_schema,pipeline._Pipeline.tz_aware] if hasattr(pipeline._Pipeline,'tz_aware') else [pydantic.computed_field,arguments_schema.generate_arguments_schema]:
  sig[x.__name__]=str(inspect.signature(x))
 sig['methods']=[s for s in dir(pipeline._Pipeline) if not s.startswith('_')]
except Exception as e:sig=str(e)[:170]
print(json.dumps(dict(files=out,signatures=sig,mask_sha=hashlib.sha256(d['mask'].encode()).hexdigest())))
"""
if __name__=='__main__':
 def run(g):return g,container(dict(mask=masks[g]),meta)
 with cf.ThreadPoolExecutor(3) as pool:print(json.dumps(dict(pool.map(run,masks))))
