import json,csv,collections
from pathlib import Path
arms=['Direct','Outer','Ground','Inner','Dual']
def write(n,rows):
 with open(n+'-12-20.csv','w') as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows)
def run():
 cases=[];rows=[];groups=[]
 for d in ['TE','SG']:
  pool=json.load(open(d+'_probes.json'))
  obs={k:{} for k in pool}
  for group,state,res in map(json.loads,open(d+'执行-12-20.jsonl')):
   for k,item in res.items():
    assert state not in obs[k]
    obs[k][state]=item
  for k,armsdata in pool.items():
   gold,target=('head','base') if d=='TE' else ('gold',k.rsplit('_',1)[1])
   tests=obs[k];controls=set(tests)-{gold,target}
   assert (len(controls)>0)==(d=='SG')
   for a in arms:
    ids=armsdata[a]['cases'];assert all(set(v[a])==set(ids) for v in tests.values())
    res=[]
    for i in ids:
     g=tests[gold][a][i];t=tests[target][a][i]
     ctrl=sum(tests[c][a][i]!='pass' for c in controls)
     rec=dict(data=d,task=k,arm=a,i=i,correct=g,target=t,control_fail=ctrl)
     cases.append(rec);res.append(rec)
    ok=bool(ids) and all(v['correct']=='pass' for v in res)
    hit=any(v['correct']=='pass' and v['target']=='reject' for v in res)
    anyfail=any(v['correct']=='pass' and v['target']!='pass' for v in res)
    clean=all(v['control_fail']==0 for v in res)
    rows.append(dict(data=d,task=k,arm=a,n=len(ids),abstain=int(not ids),correct=int(ok),hit=int(hit),flip=int(anyfail),controls=len(controls),affected=sum(any(tests[c][a][i]!='pass' for i in ids) for c in controls),joint=int(ok and hit and clean),loose=int(ok and anyfail and clean)))
  for a in arms:
   r=[v for v in rows if v['data']==d and v['arm']==a]
   groups.append(dict(data=d,arm=a,tasks=len(r),**{f:sum(v[f] for v in r) for f in 'n abstain correct hit flip affected joint loose'.split()}))
 write('逐例',cases);write('逐任务',rows);write('组别统计',groups)
 print(Path('组别统计-12-20.csv').read_text())
if __name__=='__main__':run()
