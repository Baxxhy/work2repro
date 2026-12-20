"""Historical subset calculus. Uses no new model outputs. No inference on unseen tasks."""
import csv,sys,math,itertools,collections,hashlib
from pathlib import Path
root=Path(sys.argv[1]) if len(sys.argv)>1 else Path('../20261220-154728-双基准失败对照')
def read(n):
 p=root/(n+'-12-20.csv')
 print(p.name,hashlib.sha256(p.read_bytes()).hexdigest())
 return list(csv.DictReader(p.open()))
def write(n,r):
 with open(n+'-12-20.csv','w') as f:
  w=csv.DictWriter(f,r[0].keys(),lineterminator='\n')
  w.writeheader();w.writerows(r)
t=read('TE任务');c=read('TE用例');s=read('SG任务')
d=collections.defaultdict(list)
for x in c:
 assert len(d[x['id']])+1==int(x['index'])
 d[x['id']].append(x['direction'])
assert len(t)==len({x['id'] for x in t})==517 and len(c)==6720 and len(d)==507 and len(s)==291
print('all repo, paired repos, paired PRs',len(set(x['repo'] for x in t)),len(set(x['repo'] for x in t if x['id'] in d)),len(set((x['repo'],x['pr']) for x in t if x['id'] in d)))
print('SG',len(set(x['repo'] for x in s)),collections.Counter(x['group'] for x in s))
print('SG sound',sum(int(x['sound']) for x in s))
def calc(x,b):
 y=d.get(x['id'],[])
 n,g,h,f,j=(int(x[r]) for r in ('n','pp','ff','fp','pf'))
 assert n==len(y) and all(y.count(a)==int(x[a]) for a in ('pp','ff','fp','pf'))
 if n==0:return
 k=min(b,n) if b else n
 ok=not int(x['errors'])
 prob=lambda a:math.comb(a,k)/math.comb(n,k)
 # Conditional on fixed historical case statuses. Errors external to the paired table veto a task.
 joint=(prob(g+f)-prob(g))*ok
 flip=1-prob(n-f)
 clean=prob(g+f)*ok
 def score(v):return int('fp' in v and not set(v)&{'ff','pf'} and ok)
 base=score(y)
 if k==n:assert joint==base==int(x['group']=='有翻转且Head干净')
 if n<=10:assert abs(sum(map(score,itertools.combinations(y,k)))/math.comb(n,k)-joint)<1e-9
 return dict(task=x['id'],repo=x['repo'],pr=x['pr'],cap=b or 'all',cases=n,kept=k,flip_cases=f,head_fail=h+j,errors=x['errors'],full_success=base,random_success=joint,any_flip=flip,clean_head=clean,prefix=score(y[:k]),suffix=score(y[-k:]),gain=joint*(1-base),loss=(1-joint)*base)
out=[];table=[]
for b in [1,2,3,4,5,6,8,10,12,16,24,32,0]:
 rows=[z for x in t if (z:=calc(x,b))]
 assert len(rows)==507
 out+=rows
 repos=collections.defaultdict(list)
 for z in rows:repos[z['repo']].append(z)
 a=dict(cap=b or 'all',tasks=len(rows))
 for m in ['kept','random_success','any_flip','clean_head','prefix','suffix','gain','loss']:a[m]=round(sum(z[m] for z in rows),5)
 a['macro']=round(sum(sum(z['random_success'] for z in q)/len(q) for q in repos.values())/len(repos),6)
 table.append(a)
write('保留数量对照',table);write('逐任务子集期望',out)
r=[x for x in out if x['cap']==3]
regions=[]
for k in sorted(repos):
 q=[x for x in r if x['repo']==k]
 regions.append(dict(repo=k,n=len(q),full=sum(x['full_success'] for x in q),random3=sum(x['random_success'] for x in q),delta=sum(x['random_success']-x['full_success'] for x in q)))
print('repos +,=,-',collections.Counter((v['delta']>1e-10)-(v['delta']< -1e-10) for v in regions))
print('3 vs full leave-one-repo-out',min(sum(w['delta'] for w in regions)-v['delta'] for v in regions),max(sum(w['delta'] for w in regions)-v['delta'] for v in regions))
write('仓库敏感性',regions)
print('Dirty by one witness',collections.Counter((x['flip_cases']==1) for x in r if x['flip_cases'] and not x['full_success']))
print('no flip with head failures',sum(x['flip_cases']==0 and (x['head_fail']>0 or int(x['errors'])>0) for x in r))
print('paired records with errors',[(x['task'],x['flip_cases']) for x in r if int(x['errors'])])
print('ok')
