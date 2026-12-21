"""Descriptive outcomes only. The grid has a different run order and is never a competition arm."""
import csv,sys
from pathlib import Path
from model import save
from plan import read
from results import grade
from grid_replay import points

archive='全候选回放-12-22.json'
plans=read('输入方案-12-22.json')
if '--collect' in sys.argv:
    data={}
    for k in plans:
        source='.scores' if '__' in k else '.cache/restored'
        v=read(Path('.grid',source,k+'.json'))['grid']
        for row in v.values():
            row.pop('errors',None)
            if row.get('error'):row['error']=row['error'].split(':')[0]
            for entry in row.get('trace',{}).values():entry.pop('preview',None)
        data[k]=v
    save(archive,data)
data=read(archive)
original=read('逐用例对照-12-22.json')
rows=[]
for k,t in plans.items():
    sg='__' in k
    a,b=('gold',k.rsplit('_',1)[1]) if sg else ('head','base')
    v=data[k]
    assert set(v)=={a,b}
    g,detail=grade(k,v,points(t))
    changed=[r for r in detail if r['diff']]
    other=[r for r in detail if r['point'] not in t['picks']['z3']]
    obs=[r for r in detail if r['observed']]
    raw=[r for i,r in enumerate(detail) if r['observed'] and
         v[a]['trace'][str(i)]['digest']!=v[b]['trace'][str(i)]['digest']]
    recheck=[r for r in detail if r['point'] in t['picks']['z3']]
    orig=original[k]['z3']
    def by_point(rs,key):return {tuple(r['point']):r[key] for r in rs}
    rows.append(dict(id=k,bench='SG' if sg else 'TE',n=len(detail),available=int(g['eligible']),
        observed=len(obs),all_raw_diffs=len(raw),correct_pass=sum(r['ref'] in ('pass','passed') for r in detail),
        diff=len(changed),read_diff=g['read_diff'],rejected=g['rejected'],
        still_same_diff=int(by_point(orig,'diff')==by_point(recheck,'diff')),
        still_same_outcome=int(all(by_point(orig,s)==by_point(recheck,s) for s in ('ref','fault'))),
        selected_diff=sum(r['diff'] for r in recheck),unselected=len(other),
        extra_observed=sum(r['observed'] for r in other),extra_diff=sum(r['diff'] for r in other),
        missed=int(bool(changed) and not any(r['diff'] for r in recheck))))
with open('候选空间诊断-12-22.csv','w',encoding='utf-8-sig',newline='') as f:
    writer=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
    writer.writeheader()
    writer.writerows(rows)
for name in ('SG','TE','all'):
    sample=[r for r in rows if name=='all' or r['bench']==name]
    print(name,len(sample),'points, tasks with at least one')
    for k in list(rows[0])[2:]:
        print(k,sum(r[k] for r in sample),sum(bool(r[k]) for r in sample))
