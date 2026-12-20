from test_explora import *
import sys
logs={v['task']:[log(v,t) for t in ['base','head']] for v in x if v.get('score')}
def first(t):
 es=re.findall(r'^E +(.+)',t,re.M)
 return re.sub('0x[0-9a-f]{6,}','<address>',es[0].strip()) if es else ''
r=[]
for v in x:
 if not v.get('score'):continue
 z=logs[v['task']];g=groups(v);s=caseinfo(v)
 traces={}
 for j in [0,1]:
  names=[k for k,q in s.items() if q[j]=='f']
  f=parse(z[j]);assert len(f)==len(names)
  traces[j]={k:first(t) for k,(_,t) in zip(names,f)}
 vals=Counter(e for e in traces[1].values() if e)
 rep=sum(c for e,c in vals.items() if c>1)
 same=sum(s[k]=='ff' and bool(t) and t==traces[0][k] for k,t in traces[1].items())
 r.append(dict(id=g['id'],repo=g['repo'],headfails=len(traces[1]),same_first=same,repeat_cases=rep,unique_first=len(vals),top=max(vals.values(),default=0)))
save('TE重复报错',r)
print('same first',sum(q['same_first'] for q in r),'repeat',sum(q['repeat_cases'] for q in r),sum(q['repeat_cases']>0 for q in r),'5+',sum(q['top']>=5 for q in r),sum(q['top'] for q in r if q['top']>=5))
print('no change misses',[(a['id'],a['repo']) for a in map(groups,x) if a['cfg']==0 and a['fp']])
print('top',sorted(r,key=lambda a:-a['top'])[:5])
print('sg')
s=list(csv.DictReader((D/'SG任务-12-20.csv').open()))
for r in s:
 if r['idx'] in {'115','71','274','47','55','247','89'}:print(r['id'],r['hit'])
print('cross',Counter(a['category'] for a in s if a['group']=='仅跨规格失分'))

