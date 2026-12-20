"""Post-hoc comparison, no access from verifier. Replay unaffected pipeline rows from phase 1."""
from score_pilot import D,sg,te,evaluate,read,plans,table,json,hashlib
from collections import defaultdict
other=defaultdict(dict)
for line in (D/'复验摘要-12-20.txt').read_text().splitlines():
 sha,name=line.split();assert hashlib.sha256((D/name).read_bytes()).hexdigest()==sha
for l in (D/'SG复验-12-20.jsonl').read_text().splitlines():
 part,state,results=json.loads(l)
 for k,v in results.items():other[k][state]=v
assert len(other)==6 and all(len(g)==12 for g in other.values())
for k in ('S12','S38'):other[k]=sg[k]
t2=read('TE复验-12-20.json')
delta=[];out=[]
for k in plans:
 ds='SG' if k in sg else 'TE'
 old,new=(sg[k],other[k]) if k in sg else (te[k],t2[k])
 assert old.keys()==new.keys()
 for v in old:
  for i,(a,b) in enumerate(zip(old[v],new[v],strict=True)):
   if a!=b:delta.append(dict(dataset=ds,task=k,version=v,idx=i,before=a,after=b))
 def calc(g,pick):
  if k in sg:return evaluate(g['gold'],g[k],{v:a for v,a in g.items() if v not in ('gold',k)},pick)
  return evaluate(g['head'],g['base'],{},pick)
 for arm,idx in plans[k]['arms'].items():
  b=calc(old,idx);a=calc(new,idx)
  out.append(dict(dataset=ds,task=k,arm=arm,old_joint=b['joint'],new_joint=a['joint'],old_signal=b['flip'],new_signal=a['flip'],old_cross=b['cross'],new_cross=a['cross'],old_clean=b['clean'],new_clean=a['clean'],old_assert=b['assert_joint'],new_assert=a['assert_joint']))
for ds in ['SG','TE']:
 for arm in ['draft','review','greedy','formal','enumerate']:
  subset=[r for r in out if r['dataset']==ds and r['arm']==arm]
  print('audit',ds,arm,{k:sum(a[k] for a in subset) for k in subset[0] if k.startswith(('old_','new_'))},[a['task'] for a in subset if a['new_joint']!=a['old_joint']])
print('changed',delta)
table('判据干预-12-20.csv',out)
if delta:table('判定变化-12-20.csv',delta)
