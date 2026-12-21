"""Independent finite check of the objective and of identical non-input code."""
import ast,itertools,hashlib
from pathlib import Path
from model import save
from plan import read
from choose import coverage
from build import suite

def without_points(text):
    return '\n'.join(l for l in text.splitlines() if not l.startswith('_POINTS='))

def verify():
    records=read('输入方案-12-22.json')
    outputs=read('冻结测试-12-22.json')
    seen=set()
    assert len(records)==40 and set(records)==set(outputs)
    assert not set(records).intersection(read('exclude.json'))
    for k,r in records.items():
        assert len(set(map(without_points,outputs[k].values())))==1
        for a,v in r['picks'].items():
            assert len({tuple(p) for p in v})==len(v)
            assert len(v)==len(r['picks']['direct'])<=3
            assert all(len(p)==len(r['sizes']) and all(0<=x<n for x,n in zip(p,r['sizes'])) for p in v)
            assert hashlib.sha256(outputs[k][a].encode()).hexdigest()==r['sha256'][a]
        rules=r['solver']['valid']
        grid=itertools.product(*(range(n) for n in r['sizes']))
        # Distinct attainable coverage sets suffice for exhaustive maximization.
        masks={frozenset(coverage(rules,[p])) for p in grid}
        outcomes={frozenset()}
        for _ in r['picks']['z3']:outcomes={a|b for a in outcomes for b in masks}
        best=max(map(len,outcomes))
        assert len(r['theory']['mutation'])<=len(r['theory']['z3'])<=best
        if r['solver']['status']=='sat':assert len(r['theory']['z3'])==best
        if r['picks']['mutation']!=r['picks']['z3']:assert len(r['theory']['mutation'])<best
        if Path('.runs',k).exists():
            driver=read(Path('.runs',k,'driver','result.json'))
            for a,points in r['picks'].items():
                assert outputs[k][a]==suite(driver,points,'__' in k)
        # The earliest model is frozen. Equally optimal assignments need not be identical.
        if r['picks']['z3']!=r['picks']['mutation']:
            def distance(trial):
                return sum(u!=v for a,b in zip(trial,r['picks']['mutation']) for u,v in zip(a,b))
            grid=list(itertools.product(*(range(n) for n in r['sizes'])))
            expected={p:set(coverage(rules,[p])) for p in grid}
            assert not any(distance(v)<distance(r['picks']['z3']) and
                           len(set().union(*(expected[p] for p in v)))==best
                           for v in itertools.permutations(grid,len(r['picks']['z3'])))
        seen.add(k)
    print('tasks with identical harness, bounded distinct inputs, and checked coverage optimum:',len(seen))
    assert len(seen)==40
    print('physical model requests',sum(len(v) for r in records.values() for v in r['requests'].values()))
    print('padding',sum(sum(r['padding'].values()) for r in records.values()))

if __name__=='__main__':verify()
