import os,sys,subprocess as sp,json,concurrent.futures as cf,hashlib
from pathlib import Path as P
L=P(os.environ['L'])
read=lambda p:json.loads(p.read_text())
q=read(L/'queue.json')
out=P('.replay');out.mkdir(exist_ok=True)
def save(file,v):
 t=file.with_suffix('.tmp');t.write_text(json.dumps(v));t.replace(file)
def score(k,code):
 if '__' in k:
  cmd=['ssh','-o','ClearAllForwardings=yes','-o','ConnectTimeout=25','-o','ServerAliveInterval=25','4x3090','cd /root/Baxxhy/work2/benchmarks/SpecGuardBench/blind-1221-014145 && python3 -B sg_eval.py']
  payload=dict(key=k,code=code,mode='score')
 else:
  cmd=[str(L/'.venv/bin/python'),'-B',str(L/'te_eval.py'),'--score']
  payload={k:{'final':dict(code=code)}}
 p=sp.run(cmd,input=json.dumps(payload),text=True,capture_output=True,timeout=1900)
 if p.returncode:raise ValueError(p.stderr[-450:])
 if '__' in k:return json.loads(p.stdout)
 return {side:x[k] for task,side,x in map(json.loads,p.stdout.splitlines()) if task==k}
def run(k):
 f=L/'.work'/k
 try:
  if not (f/'acceptance.py').exists():return
  a=(f/'acceptance.py').read_text();b=read(f/'draft.json')['code']
  assert hashlib.sha256(a.encode()).hexdigest()==read(f/'frozen.json')['sha256']
  for tag,code in [('final',a),('draft',b)]:
   dest=out/(k+'.'+tag+'.json')
   if dest.exists() or (tag=='final' and (f/'done.json').exists()) or (tag=='draft' and a.strip()==b.strip()):continue
   print('start',k,tag,flush=True)
   save(dest,score(k,code));print('ok',k,tag,flush=True)
 except Exception as e:print('error',k,str(e)[-220:],flush=True)
if __name__=='__main__':
 sg=sys.argv[1]=='sg'
 keys=[k for k in q if ('__' in k)==sg]
 keys.sort(key=lambda k:not k.startswith('scikit'))
 with cf.ThreadPoolExecutor(3 if sg else 2) as pool:list(pool.map(run,keys))
 print('finished')

