from ioenv import *
import collections,random
def create():
    original=read(D.parent/'20261221-172919-BlindCourtV2未见集与同预算对照'/'historical_pool.json')
    assert original==read(D/'historical_pool.json')
    dev=read(D/'excluded_dev_tasks.json')
    rng=random.Random(20261221205933)
    out={'extra':[]}
    for side,n,m in [('SG',113,10),('TE',182,83)]:
        ids=original[side]
        assert len(set(ids))==len(ids)==n and not (set(ids)&(set(dev['directed'])|set(dev['unpaired'])))
        groups=collections.defaultdict(list)
        for k in ids:groups[db[k]['repo']].append(k)
        assert len(groups)==m
        for v in groups.values():rng.shuffle(v)
        out[side]=ids
        selected=[]
        while len(selected)<30:
            names=[r for r,v in groups.items() if v]
            rng.shuffle(names)
            selected.extend(groups[r].pop() for r in names[:30-len(selected)])
        out['extra']+=selected
    save(D/'cohort.json',out)
if __name__=='__main__':create()
