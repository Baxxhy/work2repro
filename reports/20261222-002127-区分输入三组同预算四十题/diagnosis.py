"""Descriptive diagnostics on already frozen input spaces. No model or version queries."""
import csv,itertools,math
from model import save
from plan import read
from choose import coverage

def main():
    tasks=read('输入方案-12-22.json')
    table=read('逐用例对照-12-22.json')
    old=read('历史批次交集-12-22.json')
    data=[]
    for k,t in tasks.items():
        grid=list(itertools.product(*(range(n) for n in t['sizes'])))
        rules=t['solver']['valid']
        limits={p:set(coverage(rules,[p])) for p in grid}
        n=len(t['picks']['direct'])
        hist=[len(set().union(*(limits[p] for p in s))) for s in itertools.combinations(grid,n)]
        peak=max(hist)
        assert len(t['theory']['z3'])==peak
        touched=t['picks']['z3']!=t['picks']['mutation']
        stage=('no_mutant' if not rules else 'solver_changed' if touched else 'model_at_max')
        data.append(dict(id=k,bench='SG' if '__' in k else 'TE',grid=len(grid),n=n,
                     full_grid=len(grid)==n,choices=len(hist),stage=stage,
                     formula_count=len(rules),maximum=peak,
                     direct=len(t['theory']['direct']),mutation=len(t['theory']['mutation']),
                     z3=len(t['theory']['z3']),uniform_expected=sum(hist)/len(hist),
                     p_max=hist.count(peak)/len(hist) if rules else None,
                     changed_points=len(set(map(tuple,t['picks']['z3']))-set(map(tuple,t['picks']['mutation']))),
                     direct_equals_mutation=set(map(tuple,t['picks']['direct']))==set(map(tuple,t['picks']['mutation'])),
                     prior=any(k in g for g in old.values())))
    with open('求解空间-12-22.csv','w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(data[0]),lineterminator='\n')
        w.writeheader()
        w.writerows(data)
    for b in ('SG','TE','all'):
        rows=[r for r in data if r['bench']==b or b=='all']
        use=[r for r in rows if r['formula_count']]
        print(b,len(rows),'grid<=3',sum(r['full_grid'] for r in rows),'same inputs',sum(r['direct_equals_mutation'] for r in rows),
              'hypotheses',len(use),'all draws optimal',sum(r['p_max']==1 for r in use),
              'uniform-optimal expected',round(sum(r['p_max'] for r in use),3),
              'uniform expected coverage',round(sum(r['uniform_expected'] for r in use),3),
              'new points',sum(r['changed_points'] for r in rows))
if __name__=='__main__':main()
