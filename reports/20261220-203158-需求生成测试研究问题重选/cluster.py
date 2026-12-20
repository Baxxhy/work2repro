"""Does function membership predict co-failure beyond task-level failure counts?"""
import csv,sys,collections,math
from pathlib import Path
root=Path(sys.argv[1]) if len(sys.argv)>1 else Path('../20261220-154728-双基准失败对照')
t={r['id']:r for r in csv.DictReader(open(root/'TE任务-12-20.csv'))}
v={(r['id'],r['index']):r['direction'] for r in csv.DictReader(open(root/'TE用例-12-20.csv'))}
d=collections.defaultdict(lambda:collections.defaultdict(list))
for x in csv.DictReader(open('函数分组-12-20.csv')):
 d[x['task']][x['group']].append(v[x['task'],x['index']])
def pairs(n):return n*(n-1)//2
out=[]
for k,gs in d.items():
 n=sum(map(len,gs.values()));h=sum(b in ('ff','pf') for a in gs.values() for b in a)
 w=sum(pairs(len(g)) for g in gs.values());total=pairs(n)
 fail=sum(pairs(sum(b in ('ff','pf') for b in g)) for g in gs.values())
 # Cases of the same task are uniformly reassigned to the fixed group sizes.
 expected=w*pairs(h)/total if total else 0
 valid=int(h>=2 and h<n and 0<w<total and not int(t[k]['errors']))
 out.append(dict(task=k,repo=t[k]['repo'],n=n,head_failed=h,same_pairs=w,failed_pairs=fail,expected=expected,eligible=valid,excess=(fail-expected)/w if w else 0))
with open('共同失败复核-12-20.csv','w') as f:
 w=csv.DictWriter(f,out[0],lineterminator='\n');w.writeheader();w.writerows(out)
q=[a for a in out if a['eligible']]
print('eligible tasks and repositories',len(q),len(set(a['repo'] for a in q)))
print('pairs observed expected',*[sum(a[m] for a in q) for m in ['same_pairs','failed_pairs','expected']])
print('task avg excess',sum(a['excess'] for a in q)/len(q),collections.Counter((a['excess']>1e-9)-(a['excess']< -1e-9) for a in q))
print('remove largest 5',sum(a['excess'] for a in sorted(q,key=lambda a:a['same_pairs'],reverse=True)[5:])/(len(q)-5))
print('repo avg excess',sum(sum(a['excess'] for a in q if a['repo']==r)/sum(a['repo']==r for a in q) for r in set(a['repo'] for a in q))/len(set(a['repo'] for a in q)))
