from simulate import *
from duel import packet
from agent import sha
import subprocess as sp,os,datetime,hashlib
def execute(packets):
 os.environ.pop('DOCKER_CONTEXT',None);os.environ['DOCKER_HOST']='unix:///run/mutate-docker.sock'
 assert sp.check_output(['docker','info','--format','{{.DockerRootDir}}'],text=True).strip()=='/root/lby-docker'
 img='sha256:7b6aaa1e68b6b3e367a3748078e123ed19bd7312208b4dd79e1ca401a95f02e6'
 wrapper="""import json,subprocess as sp,sys,concurrent.futures as cf
data,code=json.load(sys.stdin)
def run(e):
 k,arm,p=e
 r=sp.run([sys.executable,'-B','-c',code],input=json.dumps({k:{arm:p}}),capture_output=True,text=True,timeout=40,check=True)
 return k,arm,json.loads(r.stdout)[k][arm]
out={k:{} for k in data}
with cf.ThreadPoolExecutor(3) as ex:
 for k,a,r in ex.map(run,[(k,a,p) for k,g in data.items() for a,p in g.items()]):out[k][a]=r
print(json.dumps(out))"""
 cmd=['docker','run','--rm','--pull=never','--network','none','-i','--user','65534:65534','--read-only','--tmpfs','/tmp:rw,exec,size=256m','--cap-drop=ALL','--security-opt','no-new-privileges','--memory=2g','--cpus=3','--pids-limit=128','-w','/tmp','-e','HOME=/tmp',img,'python','-B','-c',wrapper]
 return json.loads(sp.check_output(cmd,input=json.dumps([packets,Path('inside.py').read_text()]),text=True,timeout=300))
def active(g):
 return all(v=='pass' for v in g['plus'].values()) and 'reject' in g['minus'].values()
def original(k):
 p=read('SG_probes.json')[k]['Dual']
 return parse(p['code'].split('\ndef test_scenario_')[0])
def repair(k,r):
 if not k.startswith('test_'):return
 x=read('接口对弈初测-12-20.json')[k]
 if active(x):return
 ask(Path('.work')/k,'apifix',DRAFT+"""\nRepair an existing test module using a fallible independent API simulation. Preserve primary IDs and intent. Resolve import, schema mode, protocol, runtime or assertion issues for the actual PUBLIC contract. plus is an independent plausible API stub and minus is a one-fault variant, possibly inaccurate. Require all plus to pass and at least one explicit rejection on minus where justified. Do not match simulator internals or use mocks. Only allowed inspect usage is from inspect import Parameter. No markdown.""",dict(r,src=original(k),simulated=x,signatures=(surface(True) if needs(k) else surface())[k]['public'],api=read('公开签名-12-20.json')),parse)
def run(after):
 data=read('SG_probes.json');payload={};cache={};candidates={}
 for k,arms in data.items():
  src=original(k);p=Path('.work')/k
  if after and not active(read('接口对弈初测-12-20.json')[k]):src=parse(raw(k,'apifix'))
  sim=parse_sim(raw(k,'simulate'));ids=arms['Dual']['cases']
  candidates[k]=packet(src,{i:int(i) for i in ids})
  payload[k]={a:packet(sim+'\ninstall('+str(a=='minus')+')\n'+src,{i:int(i) for i in ids}) for a in ['plus','minus']}
  cache[k]={n:read(p/(n+'.json')) for n in ['simulate','apifix'] if (p/(n+'.json')).exists()}
 dump('接口替身-12-20.json',cache)
 results=execute(payload)
 dump('接口对弈'+('复测' if after else '初测')+'-12-20.json',results)
 print([(k,active(v)) for k,v in results.items()],flush=True)
 if after:
  for k in data:data[k]={'Dual':data[k]['Dual'],'Adapter':candidates[k]}
  dump('SG_api.json',data)
  with open('补验冻结-12-20.txt','w') as h:
   print('#',datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).isoformat(),file=h)
   for f in ['SG_api.json','sg_api.py','inside.py','接口替身-12-20.json','接口对弈初测-12-20.json','接口对弈复测-12-20.json','接口代理补验预案-12-20.md','adapter.py']:print(hashlib.sha256(Path(f).read_bytes()).hexdigest(),f,sep='  ',file=h)
if __name__=='__main__':
 run(False);launch(repair);run(True)
