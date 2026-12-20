"""Aggregate archived per-task scores and optional, separately replayed environments."""
import csv,hashlib,json,sys,collections,re
from pathlib import Path as P
dest=P(__file__).parent
root=P('lite517')
def digest(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def write(name,rows):
 with (dest/(name+'-12-20.csv')).open('w',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
  w.writeheader();w.writerows(rows)
rows=json.load(open(root/'saved.json'))
assert len(rows)==517 and len(set(a['task'] for a in rows))==517
def changes(a):
 k=a['task']
 for group in ['taskiq','repaired','second','extra']:
  d=root/group/k
  f=d/'score.json'
  if not f.is_file():continue
  test=d/'test_generated.py'
  assert digest(test)==a.get('test_sha',a['original_sha'])
  s=json.load(f.open())
  assert s['pr']==int(k[:4]) and s['base'].keys()==s['head'].keys() and s['entry']
  if 'score' in a:assert a['score']['head'].keys()==s['head'].keys()
  a.update(score=s,test_sha=digest(test),sha=digest(f),path=str(f),replay=group)
  for side in ['base','head']:
   log=(d/(side+'.log')).read_text(errors='replace')
   assert 'Wrote JSON report' in log
   a[side+'_counts']={b:int(n) for n,b in re.findall(r'\b(\d+) (errors?|passed|failed|skipped|xfailed|xpassed|deselected)\b',log[-1200:])}
def count(a):
 s=a.get('score',{'head':{},'base':{}})
 n=len(s['head']);h=sum(v=='pass' for v in s['head'].values())
 m=sum(v=='pass' and s['base'][t]=='fail' for t,v in s['head'].items())
 c=a.get('head_counts',{})
 return dict(cases=n,passed=h,f2p_cases=m,errors=c.get('error',0)+c.get('errors',0),skipped=sum(c.get(x,0) for x in ['skipped','xfailed']))
def aggregate(label,include_retry,include_fix):
 groups=collections.defaultdict(list)
 for a in rows:
  g=groups[(a['repo'],a['pr'])]
  if a['source']=='baseline' or (a['source']=='retry1' and include_retry) or (include_fix and 'replay' in a):
   if 'score' in a:g.append(a)
 total=collections.Counter((r['repo'],r['pr']) for r in rows)
 prs=[]
 for (repo,p),items in groups.items():
  def union(key):return {tuple(x) for a in items for x in a['score'][key]}
  entry,change,hits=map(union,['entry','change','hits'])
  vals=[count(a) for a in items]
  n,h,m,e,sk=[sum(v[key] for v in vals) for key in count({})]
  full=len(items)==total[repo,p]
  strict=int(full and m and n==h and not e)
  taskstrict=int(any(v['f2p_cases'] and v['cases']==v['passed'] and not v['errors'] for v in vals))
  prs.append(dict(scope=label,repo=repo,pr=p,expected=total[repo,p],paired=len(items),cases=n,passed=h,flips=m,errors=e,skipped=sk,detected=int(m>0),strict=strict,strict_task=taskstrict,entry=len(entry),ec_hit=len(entry&hits),change=len(change),cfg_hit=len(change&hits)))
 assert len(prs)==330
 def S(k):return sum(a[k] for a in prs)
 def mean(d,h):
  rates=[a[h]/a[d] for a in prs if a[d]]
  return len(rates),round(100*sum(rates)/330,4),round(100*sum(rates)/len(rates),4)
 n,ec,ec_valid=mean('entry','ec_hit')
 m,cfg,cfg_valid=mean('change','cfg_hit')
 result=dict(scope=label,tasks=S('paired'),prs=sum(x['paired']>0 for x in prs),complete=sum(x['expected']==x['paired'] for x in prs),cases=S('cases'),passed=S('passed'),HP=round(S('passed')*100/S('cases'),4),flips=S('flips'),detected=S('detected'),F2P=round(S('detected')*100/330,4),strict_pr=S('strict'),strict_pct=round(S('strict')*100/330,4),strict_task_pr=S('strict_task'),strict_task_pct=round(S('strict_task')*100/330,4),EC=ec,CFG=cfg,Num=round(S('cases')/517,4),ec_n=n,ec_valid=ec_valid,cfg_n=m,cfg_valid=cfg_valid,errors=S('errors'),skipped=S('skipped'),num_valid=round(S('cases')/S('paired'),4))
 print(result)
 allprs.extend(prs);summary.append(result)
allprs=[];summary=[]
aggregate('first',False,False)
aggregate('saved',True,False)
for a in rows:
 a['before']=count(a)
 a['before_sha']=a.get('sha','')
 changes(a)
aggregate('first_fixed',False,True)
aggregate('fixed',True,True)
write('指标',summary)
write('逐PR',allprs)
table=[]
for a in rows:
 t={k:a.get(k,'') for k in ['task','split','repo','pr','source','no_docs','missing','replay','original_sha','test_sha','before_sha','sha']}
 t.update({'before_'+k:v for k,v in a['before'].items()})
 t.update(count(a))
 table.append(t)
write('任务明细',table)
print('replay',collections.Counter(t['replay'] for t in table),'missing',[(a['task'],a['repo']) for a in table if not a['cases']])
print('no_docs',[a['task'] for a in table if a['no_docs']])
print('coverage missing',[(r['repo'],r['pr']) for r in allprs if r['scope']=='fixed' and not r['change']])
print('errors',[(r['task'],r['errors']) for r in table if r['errors']])
(root/'merged.json').write_text(json.dumps(rows))
