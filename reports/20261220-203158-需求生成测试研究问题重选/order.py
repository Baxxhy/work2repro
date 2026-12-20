"""Evaluate the order in the archived mapping, never assume it is generation order."""
import csv,collections,sys,hashlib,math
from pathlib import Path
data=Path(sys.argv[1]) if len(sys.argv)>1 else Path('../20261220-154728-双基准失败对照')
tr=list(csv.DictReader(open(data/'TE任务-12-20.csv')))
d=collections.defaultdict(list)
for r in csv.DictReader(open(data/'TE用例-12-20.csv')):d[r['id']].append(r['direction'])
tasks={r['id']:r for r in tr if r['id'] in d}
assert len(tasks)==507
def score(r,v):
 return int('fp' in v and not set(v)&{'ff','pf'} and int(r['errors'])==0)
caps=[1,2,3,4,5,6,8,10,12,16,24,32,0]
def prefix(k,n):return score(tasks[k],d[k][:n or None])
def write(n,out):
 with open(n+'-12-20.csv','w') as f:
  w=csv.DictWriter(f,out[0],lineterminator='\n');w.writeheader();w.writerows(out)
def repo(k):return tasks[k]['repo']
agg=collections.defaultdict(collections.Counter)
for k in tasks:
 for n in caps:agg[repo(k)][n]+=prefix(k,n)
choice={r:max(caps,key=lambda n:sum(v[n] for t,v in agg.items() if t!=r)) for r in agg}
out=[]
for k,r in tasks.items():
 v=d[k];c=choice[repo(k)];n=c or len(v);sub=v[:n]
 out.append(dict(task=k,repo=repo(k),pr=r['pr'],cap=c,full=prefix(k,0),prefix=prefix(k,c),suffix=score(r,v[-n:]),head_ok=int(not set(sub)&{'ff','pf'} and not int(r['errors'])),flip=int('fp' in sub),flip_full=int('fp' in v),before=len(v),after=len(sub),first_flip=v.index('fp')+1 if 'fp' in v else '',first_bad=next((i+1 for i,b in enumerate(v) if b in ('ff','pf')),'')))
write('跨仓库顺序复核',out)
print('choice over repos',collections.Counter(choice.values()))
print({a:sum(r[a] for r in out) for a in ['full','prefix','suffix','head_ok','flip','flip_full','before','after']})
print('transition',collections.Counter((r['full'],r['prefix']) for r in out))
print('top gains and losses')
u=collections.Counter()
for r in out:u[r['repo']]+=r['prefix']-r['full']
print(u.most_common(5),u.most_common()[-5:])
print('gainers losers',sum(a>0 for a in u.values()),sum(a<0 for a in u.values()))
print('gain examples', [r['task'] for r in out if r['full']<r['prefix']][:10])
print('loss examples', [r['task'] for r in out if r['full']>r['prefix']][:10])
print('historical order clean prefix reaches',sum(bool(r['first_flip']) and (not r['first_bad'] or r['first_bad']>r['first_flip']) for r in out))
print('any_f2p',sum(r['flip_full'] for r in out))
