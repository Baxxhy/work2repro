"""Outcome-independent, repository-balanced random draw on both Lite lists."""
import random,json,os
from pathlib import Path
from collections import defaultdict
from model import save

def draw(pool,skip):
    rng=random.Random(20261222131348)
    groups=defaultdict(list)
    for k in sorted(pool.keys()-skip):
        groups[pool[k]].append(k)
    names=sorted(groups)
    rng.shuffle(names)
    for name in names:rng.shuffle(groups[name])
    ids=[groups[name][i] for i in range(20) for name in names if len(groups[name])>i]
    assert len(ids)>=20
    return ids

if __name__=='__main__':
    root=Path(os.environ['B'])
    sg={k:k.split('.')[0] for k in json.load(open('.cache/sg.json'))}
    te={r['task']:r['repo'] for r in json.load(open(root/'lite517/merged.json'))}
    skip=set(json.load(open('exclude.json')))
    docs=json.load(open(root/'data.json'))
    entries={(n,i):keys for n,i,_,keys in json.load(open(root/'tasks.json'))}
    def documented(k):
        n,i=map(int,k.split('-'))
        d=json.loads(docs[n]['documentation'])
        return any(d.get(sym) for sym in entries[n,i])
    ids=draw(sg,skip)[:20]+[k for k in draw(te,skip) if documented(k)][:20]
    Path('sample.txt').write_text('\n'.join(ids)+'\n')
    for pool in [sg,te]:
        chosen=[k for k in ids if k in pool]
        print('pool',len(pool),'available',len(pool.keys()-skip),'sample',len(chosen))
        for k in chosen:print(k,pool[k])
