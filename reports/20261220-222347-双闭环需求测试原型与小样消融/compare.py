import os,json,sys,tempfile,shutil,csv
from pathlib import Path
import score
from audit import metrics,read
def get(file):
 result={}
 for group,state,pool in map(json.loads,open(file)):
  for k,arms in pool.items():
   for a,events in arms.items():
    key=k,state,a
    assert key not in result
    result[key]=events
 return result
def check():
 root=Path.cwd()
 changes=[]
 with tempfile.TemporaryDirectory() as name:
  dest=Path(name)
  for d in ('TE','SG'):
   f=d+'执行-12-20.jsonl'
   iso=d+'独立执行-12-20.jsonl'
   before=get(f);after=get(iso)
   if d=='SG':
    before.update(get('SG补验-12-20.jsonl'))
    assert all(read('SG_isolated.json')[k]==dict(v,Adapter=read('SG_api.json')[k]['Adapter']) for k,v in read('SG_probes.json').items())
   assert set(before)==set(after)
   for k,s,a in sorted(before):
    x=before[k,s,a];y=after[k,s,a]
    assert set(x)==set(y)
    for i in x:
     if x[i]!=y[i]:changes.append(dict(data=d,task=k,state=s,arm=a,i=i,shared=x[i],isolated=y[i]))
   shutil.copy(iso,dest/f);shutil.copy(d+'_probes.json',dest)
  try:
   os.chdir(dest);score.run()
   for f in dest.glob('*.csv'):shutil.copy(f,root/('独立'+f.name))
  finally:os.chdir(root)
 if changes:score.write('进程差异',changes)
 print('changed cases',len(changes),set(v['task'] for v in changes))
 _,m=metrics('SG独立执行-12-20.jsonl',['Dual','Adapter'])
 for r in csv.DictReader(open('接口补验逐题-12-20.csv')):
  assert all(int(r[f])==v for f,v in m[r['task'],r['arm']].items())
 rows=list(csv.DictReader(open('独立逐任务-12-20.csv')))
 assert len(rows)==80
 for a in score.arms:
  r=[v for v in rows if v['arm']==a]
  print(a,{f:sum(int(v[f]) for v in r) for f in ['correct','hit','joint','loose','abstain']})
  print('correct:',[v['task'] for v in r if v['correct']=='1'])
 print('PASS')
if __name__=='__main__':check()
