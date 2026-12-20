import sys,json,hashlib,datetime
from pathlib import Path
from agent import dump
import agent,audit
def deny(*a,**kw):raise RuntimeError('inference disabled')
agent.sp.run=deny
seeds=audit.seeds=json.load(open('SG_probes.json'))
rows=list(map(json.loads,open('.inputs')))
if sys.argv[1]=='audit':
 notes={r['key']:audit.inspect(r,seeds[r['key']]['solo_cross']) for r in rows}
 dump('独立审查-12-20.json',notes)
 dump('.packet',[seeds,notes])
else:
 data={};logs={}
 for r in rows:
  k=r['key'];data[k]={};logs[k]={}
  for a in ['audit','self','rule','note','checked']:
   if a!='audit':audit.job((r,a))
   rec=json.loads((Path('.work')/k/(a+'.json')).read_text())
   assert rec['model']==agent.MODEL
   logs[k][a]=[rec['key'],rec['history']]
   if a!='audit':data[k][a]=audit.parse(rec['answer'])
 assert len(data)==28
 dump('SG_review.json',data);dump('补验推理-12-20.json',logs)
 with open('补验冻结-12-20.txt','x') as f:
  print(datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).isoformat(),file=f)
  for n in '探索补验设计-12-20.md audit.py witness.py collect.py 独立审查-12-20.json 见证检查-12-20.json SG_review.json 补验推理-12-20.json'.split():print(hashlib.sha256(Path(n).read_bytes()).hexdigest(),n,file=f)
