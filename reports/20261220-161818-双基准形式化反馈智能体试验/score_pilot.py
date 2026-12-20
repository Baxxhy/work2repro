import csv,json,hashlib,itertools
from collections import defaultdict,Counter
from pathlib import Path as P
from verifier import generate,table
from math import comb
D=P(__file__).resolve().parent
def read(fn):return json.loads((D/fn).read_text())
for name in ['冻结摘要-12-20.txt','SG冻结-12-20.txt']:
 for line in (D/name).read_text().splitlines()[1:]:
  digest,fn=line.split();assert hashlib.sha256((D/fn).read_bytes()).hexdigest()==digest
contracts=read('约束与输入-12-20.json');plans=read('冻结选择-12-20.json')
assert {k:generate(t) for k,t in contracts.items()}==plans
assert all(plans[k]==p for k,p in read('sg_freeze.json').items())
assert {k:t['pool'] for k,t in contracts.items() if k.startswith('S')}==read('sg_pool.json')
sg=defaultdict(dict);te=read('TE逐例-12-20.json')
for line in (D/'SG逐例-12-20.jsonl').read_text().splitlines():
 part,state,results=json.loads(line)
 for k,v in results.items():
  assert state not in sg[k];sg[k][state]=v
assert len(sg)==len(te)==8 and set(sg)|set(te)==set(plans)
details=[];random=[];summary=[];individual=[]
def evaluate(good,bad,ctrl,pick):
 assert all(len(v)==8 for v in [good,bad,*ctrl.values()])
 ok=lambda x:x=='pass'
 flip=[i for i in pick if ok(good[i]) and not ok(bad[i])]
 clean=all(ok(good[i]) for i in pick)
 cross=[k for k,v in ctrl.items() if any(not ok(v[i]) for i in pick)]
 strong=[i for i in flip if bad[i]=='fail']
 return dict(joint=int(clean and bool(flip) and not cross),clean=int(clean),flip=int(bool(flip)),
   assert_joint=int(clean and bool(strong) and not cross),nflips=len(flip),npass=sum(ok(good[i]) for i in pick),
   nassert=len(strong),cross=len(cross),nonassert=sum(r[i].startswith('error') for i in pick for r in (good,bad)))
for k,p in plans.items():
 if k in sg:
  ds='SG';g=sg[k]['gold'];b=sg[k][k];ctrl={i:j for i,j in sg[k].items() if i not in ('gold',k)}
  assert len(ctrl)==(7 if k in ('S12','S38') else 10)
 else:
  ds='TE';g=te[k]['head'];b=te[k]['base'];ctrl={}
 assert 'unscored' not in g+b
 def score(s):return evaluate(g,b,ctrl,s)
 q=[score(s) for s in itertools.combinations(range(8),3)]
 def value(field):return sum(r[field] for r in q)
 random.append(dict(ds=ds,task=k,subsets=len(q),joint=value('joint'),clean=value('clean'),flip=value('flip'),assert_joint=value('assert_joint')))
 for i in range(8):
  individual.append(dict(ds=ds,task=k,i=i,ref=g[i],target=b[i],controls=' '.join(j for j,r in ctrl.items() if r[i]!='pass'),arms=' '.join(k1 for k1,s1 in p['arms'].items() if i in s1)))
 for arm,pick in dict(p['arms'],pool=list(range(8))).items():
  cov=p['coverage'].get(arm,p['faults']-len(p['unreachable']))
  details.append(dict(ds=ds,task=k,arm=arm,pick=' '.join(map(str,pick)),covered=cov,faults=p['faults'],**score(pick)))
 print(k,' '.join(g),'|',' '.join(b),[a['joint'] for a in details[-6:]],'random',value('joint'))
for ds in ('SG','TE'):
 for arm in ('draft','review','greedy','formal','enumerate','pool'):
  g=[r for r in details if r['ds']==ds and r['arm']==arm]
  assert len(g)==8
  summary.append(dict(ds=ds,arm=arm,**{k:sum(r[k] for r in g) for k in ['joint','assert_joint','clean','flip','npass','nflips','nassert','cross','nonassert','covered','faults']}))
  print(*summary[-1].values())
 for field in ['joint','assert_joint','flip','clean']:print(ds,field,'random',sum(r[field] for r in random if r['ds']==ds)/56)
 for other in ['draft','review','greedy','enumerate']:
  for measure in ['joint','assert_joint']:
   ix={r['task']:r for r in details if r['ds']==ds and r['arm']==other}
   g=[r for r in details if r['ds']==ds and r['arm']=='formal']
   print(ds,other,measure,'won',[r['task'] for r in g if r[measure]>ix[r['task']][measure]],'lost',[r['task'] for r in g if r[measure]<ix[r['task']][measure]],'same suite',sum(r['pick']==ix[r['task']]['pick'] for r in g))
table('逐任务各组-12-20.csv',details);table('真实行为-12-20.csv',individual);table('各组汇总-12-20.csv',summary);table('随机三例-12-20.csv',random)
