from results import *
def table(n):
    with open(n+'-12-22.csv',encoding='utf-8-sig') as h:return list(csv.DictReader(h))
mech=table('机制逐题')
rels=table('关系追踪')
trials=table('对抗追踪') if Path('对抗追踪-12-22.csv').exists() else []
scores=table('正式逐题')
usage=table('调用核验')
rows=[]
for bench in ('SG','TE','ALL'):
    def here(r):return bench=='ALL' or r['bench']==bench
    def record(name,seq):
        prior=base=None
        for label,s in seq:
            n=len(s)
            k=len(set(a[0] for a in s))
            if base is None:base=(k,n)
            if prior is None:prior=base
            rows.append(dict(bench=bench,path=name,stage=label,tasks=k,total=40 if bench=='ALL' else 20,units=n,initial=base[1],prev=prior[1],conversion=round(n/prior[1],4) if prior[1] else '',prev_tasks=prior[0],task_conversion=round(k/prior[0],4) if prior[0] else ''))
            prior=(k,n)
    links=[r for r in rels if r['arm']=='Full' and here(r)]
    def rp(r):return (r['task'],int(r['relation']))
    stages=[('planned',set(map(rp,links)))]
    for stage,func in [('quoted',lambda r:int(r['quote'])),('calls with bound inputs',lambda r:int(r['bindings']))]:
        stages.append((stage,stages[-1][1]&{rp(r) for r in links if func(r)}))
    def constraints(r):
        return [True,int(r['quoted']),int(r['executed']),int(r['decidable']),int(r['flag']),int(r['draft_changed']),int(r['resolved']),int(r['task_hit_gain']),int(r['task_strict_gain'])]
    names=['candidate','quoted proposal','injected','decidable','flag','file changed','same challenge fixed','also new task hit','also strict gain']
    for i,name in enumerate(names):
        stages.append((name,stages[-1][1]&{(r['task'],link) for r in trials if r['arm']=='Full' and here(r) and all(constraints(r)[:i+1]) for link in json.loads(r['relations'])}))
    record('Full-linked',stages)
    for arm in ('D2','Full'):
        seq=[]
        for i,name in enumerate(names):
            seq.append((name,{(r['task'],r['trial']) for r in trials if r['arm']==arm and here(r) and all(constraints(r)[:i+1])}))
        record(arm+'-trial',seq)
write('连续追踪',rows)
dist=[]
for a in sorted(set(r['arm'] for r in scores)):
    for repo in sorted(set(r['repo'] for r in scores)):
        rs=[r for r in scores if r['arm']==a and r['repo']==repo]
        dist.append(dict(bench=rs[0]['bench'],repo=repo,arm=a,n=len(rs),**{k:sum(int(r[k]) for r in rs) for k in ['strict','clean','hit','pair','tests','passed','entry']}))
write('项目分布',dist)
diffs=[]
for a,b in [('B0','draftB0'),('B1','draftB0'),('D1','draftD1'),('D2','draftB0'),('Full','draftD1'),('D1R','draftD1'),('Full','B0'),('D1','B0'),('D2','B1'),('Full','D1R'),('Full','B1')]:
    for k in keys:
        x,y=[next(r for r in scores if r['task']==k and r['arm']==z) for z in (a,b)]
        diffs.append(dict(task=k,bench=x['bench'],arm=a,vs=b,**{m:int(x[m])-int(y[m]) for m in 'strict clean hit spill pair tests passed entry'.split()}))
write('逐题变化',diffs)
for a in ('D2','Full'):
    print(a,collections.Counter(r['outcome'] for r in trials if r['arm']==a))
print('plan',collections.Counter((r['kind'],r['quote']) for r in rels if r['arm']=='D1'))
print('changed',collections.Counter(r['arm'] for r in usage if int(r['changed'])))
