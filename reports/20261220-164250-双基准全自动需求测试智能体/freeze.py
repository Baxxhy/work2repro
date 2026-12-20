from auto import *
import re,sys
def inspect_source(src):
 m=ast.parse(src)
 for t in ast.walk(m):
  if isinstance(t,ast.Import):modules=[a.name for a in t.names]
  elif isinstance(t,ast.ImportFrom):modules=[t.module or '']
  else:modules=[]
  for mod in modules:
   assert mod.split('.')[0] not in 'subprocess socket ctypes requests urllib http ftplib multiprocessing'.split(),mod
  if isinstance(t,ast.Call):
   assert ast.unparse(t.func).split('.')[-1] not in 'exec eval compile __import__ system popen getsource getenv skip xfail'.split()
def materialize(data):
 traces={};pools={'SG':{},'TE':{}}
 for k,r in data.items():
  assert re.fullmatch('[a-zA-Z0-9_-]+',k)
  inspect_source(r['source'])
  suites,traces[k]=build(r)
  d=Path('.suites')/k;d.mkdir(parents=True,exist_ok=True)
  for a in ARMS:(d/('test_'+a+'.py')).write_text(suites[a])
  pools['SG' if k.startswith('test_') else 'TE'][k]=dict(probe=suites['probe'],suites={a:suites[a] for a in ARMS},names=list(traces[k]['checks']))
 return traces,pools
if __name__=='__main__':
 if '--replay' in sys.argv:data=json.load(open('生成记录-12-20.json'))
 else:
  data={}
  for r in map(json.loads,open('.inputs')):
   k=r['key'];d=Path('.work')/k
   if not all((d/(a+'.json')).exists() for a in ('draft','review','self','contract')):continue
   import agent
   def forbid(*args,**kwargs):raise RuntimeError('uncached call')
   agent.sp.run=forbid
   data[k]=infer(d,r['text'],r['context'],True)
 print('ready',len(data))
 traces,pools=materialize(data)
 if '--check' not in sys.argv:
  assert len(data)==56 and all(len(p)==28 for p in pools.values())
  if '--replay' in sys.argv:assert traces==json.load(open('断言决策-12-20.json'))
  else:
   dump('生成记录-12-20.json',data);dump('断言决策-12-20.json',traces)
  for a,pool in pools.items():dump(a+'_probes.json',pool)
