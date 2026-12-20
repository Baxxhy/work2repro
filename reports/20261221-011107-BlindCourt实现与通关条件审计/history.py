"""No execution. Empty model partition isolates the built-in raises rule."""
import json,csv,ast,collections
from pathlib import Path as P
from blindcourt import BlindSpecInput,EpistemicPartition,CausalContrastAuditor
d=next(P('..').glob('20261220-231451-*'))
db=json.load(open('抽样-12-21.json'))
te=json.load((d/'TE_suites.json').open())
rows=[]
for k in db:
 if k not in te:continue
 v=te[k]
 spec=BlindSpecInput(k,v['text'],[])
 quarantine={f.test_name for f in CausalContrastAuditor().audit(spec,EpistemicPartition(),v['code']) if f.kind=='undefined_raises'}
 need=set()
 for f in ast.parse(v['code']).body:
  if isinstance(f,ast.FunctionDef):
   a=f.args
   if len(a.args)+len(a.posonlyargs)>len(a.defaults) or any(i is None for i in a.kw_defaults):need.add(f.name)
 for idx,name in enumerate(v['ids']):
  test=name.split('[',1)[0].split('::')[-1]
  rows.append(dict(task=k,repo=v['repo'],index=idx+1,test=test,params=int(test in need),marked=int(test in quarantine)))
hist=json.load((d/'TE历史-12-20.json').open())
dec=json.load((d/'TE决策-12-20.json').open())
for r in rows:
 k=r['task']
 assert te[k]['ids']==dec[k]['ids'] and len(hist[k])==len(te[k]['ids'])
 r['previous_direction']=hist[k][r['index']-1]
with open('历史逐例-12-21.csv','w') as f:
 w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows)
for col in ('index','params','marked'):
 s=[x for x in rows if x[col]]
 print(col,len(s),len({x['task'] for x in s}),collections.Counter(x['previous_direction'] for x in s))
 print('fp by repo',collections.Counter(x['repo'] for x in s if x['previous_direction']=='fp'))
