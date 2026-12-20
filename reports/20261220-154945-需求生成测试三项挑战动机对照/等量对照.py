"""Conditional on retained case count, or retained case and function counts. Never fits thresholds."""
from pathlib import Path as P
import csv,math
from collections import Counter,defaultdict
D=P(__file__).resolve().parent
def read(f):return list(csv.DictReader((D/(f+'-12-20.csv')).open()))
groups=defaultdict(list)
for a in read('逐函数'):
 groups[a['task']].append(tuple(map(int,(a['pp'],a['fp'],a['ff'],a['pf'],a['raises']))))
rows=[]
for r in read('逐任务'):
 if not int(r['conservative_drop']):continue
 assert not any(int(r[f]) for f in ['err','skip','unknown_fn'])
 g=groups[r['task']];keep=[v for v in g if v[-1]!=1]
 m=sum(sum(v[:4]) for v in keep);n=len(keep)
 assert m==int(r['n'])-int(r['conservative_cases_removed'])
 # Exact enumeration by dynamic programming, count each subset of functions once.
 c=Counter({(0,0,False,False):1})
 for pp,fp,ff,pf,_ in g:
  for (i,j,b,h),v in list(c.items()):
   u=i+pp+fp+ff+pf
   if u<=m and j+1<=n:c[u,j+1,b or bool(ff+pf),h or bool(fp)]+=v
 total=sum(c[m,n,b,h] for b in (0,1) for h in (0,1))
 assert total>0
 selected=int(int(r['conservative_fp'])>0 and not int(r['conservative_bad']))
 orig=int(int(r['fp'])>0 and int(r['clean']))
 rows.append([r['task'],r['repo'],len(g),n,m,total,orig,selected,c[m,n,False,True]/total,(c[m,n,False,True]+c[m,n,True,True])/total,int(int(r['conservative_fp'])>0)])
with (D/'同函数数与用例数-12-20.csv').open('w') as f:
 w=csv.writer(f,lineterminator='\n');w.writerow(['task','repo','fn','keep','cases','choices','before_joint','after_joint','random_joint','random_detect','after_detect']);w.writerows(rows)
for title,g in [('全部',rows),('可选择',[a for a in rows if a[5]>1])]:
 print(title,len(g),len(set(a[1] for a in g)),[round(sum(a[i] for a in g),5) for i in range(6,11)])
print('改进组',[(a[0],a[5],round(a[8],4)) for a in rows if a[7]>a[6]])
R=read('逐任务')
print('移除数',sum(int(a[2])-int(a[3]) for a in rows),'空集',sum(not a[4] for a in rows))
for mode in ('conservative','allraises'):
 pr=defaultdict(list)
 for a in R:pr[a['repo'],a['pr']].append(a)
 for pre in [True,False]:
  def ok(a):
   n=int(a['n'])
   if not pre:n-=int(a[mode+'_cases_removed'])
   return n>0 and not int(a['err']) and (bool(int(a['clean'])) if pre else not int(a[mode+'_bad']))
  def detected(a):return int(a['fp'] if pre else a[mode+'_fp'])>0
  print(mode,'before' if pre else 'after','strict,any joint,flip,empty',sum(all(map(ok,g)) and any(map(detected,g)) for g in pr.values()),sum(any(ok(a) and detected(a) for a in g) for g in pr.values()),sum(any(map(detected,g)) for g in pr.values()),sum(int(a['n'])>0 and not pre and int(a[mode+'_cases_removed'])==int(a['n']) for a in R))
 print('lost detection',Counter(a['repo'] for a in R if int(a['fp'])>0 and int(a[mode+'_fp'])==0))
print('no doc',[(r['task'],r['conservative_drop']) for r in R if r['no_docs']=='True'])
