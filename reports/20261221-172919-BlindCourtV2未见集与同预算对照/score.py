"""Post-generation only. Nothing from this module enters model prompts."""
from ioenv import *

def measure(k,code):
    if not code:return dict(eligible=False,clean=False,hit=False,strict=False,empty=True)
    if sg(k):
        v=remote(k,'score',code=code)
        main=k.rsplit('_',1)[1]
        states=lambda a:[x['status'] for x in a.get('items',{}).values()]
        ok=main in v and 'gold' in v and all(states(r) and not r.get('collection') and r['items'].keys()==v['gold']['items'].keys() for r in v.values())
        clean=ok and all(t=='pass' for t in states(v['gold']))
        hit=ok and any(t in ('error','reject') for t in states(v[main]))
        cross=ok and any(t!='pass' for n,r in v.items() if n not in ('gold',main) for t in states(r))
        return dict(eligible=ok,clean=clean,hit=hit,strict=clean and hit and not cross,fp=ok and not clean,miss=ok and not hit,cross=cross)
    v=te(k,{'eval':dict(code=code,runner='pytest')},True)
    a,b=[v[s]['eval'] for s in ('base','head')]
    ok=bool(a['items']) and not (a['collection'] or b['collection']) and a['items'].keys()==b['items'].keys()
    flips=[n for n,r in a['items'].items() if ok and r['status'] in ('reject','fail') and b['items'][n]['status']=='pass']
    clean=ok and all(r['status']=='pass' for r in b['items'].values())
    return dict(eligible=ok,clean=clean,hit=bool(flips),strict=bool(flips) and clean,f2p=flips)

def grade(k,arms):
    path=D/'.runs'/k
    data={a:read(path/a/'frozen.json') for a in arms}
    cache={};res={}
    for a,v in data.items():
        row={}
        for key in ['draft','code']:
            code=v[key]
            if code not in cache:cache[code]=measure(k,code)
            row[key]=cache[code]
        row.update(calls=v['calls'],seconds=v['seconds'],matrix=v['table']['complete'],accepted=v['accepted'],
                   probed=sum(o['label'] in ('Verified','Protected-F2P','Vacuous','Over-Constrained') for o in v['states'].values()),
                   cases=len(v['states']),sha=hashlib.sha256(v['code'].encode()).hexdigest())
        assert 0<=v['calls']<=6
        res[a]=row
    save(path/'paired.json',res)
