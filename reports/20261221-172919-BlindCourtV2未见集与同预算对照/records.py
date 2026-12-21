from ioenv import *
import csv,collections
def record():
    universe=read(D/'excluded_dev_tasks.json')
    pool=read(D/'historical_pool.json')
    reasons=universe['directed']
    evidence={}
    for typ in ['SG','TE']:
        ids={k for k in db if sg(k)==(typ=='SG')}-set(universe['unpaired'])
        active=ids&reasons.keys()
        def dist(keys):return dict(collections.Counter(db[k]['repo'] for k in keys))
        assert set(pool[typ])==ids-active
        # List only identifiers and provenance, never historical task outcomes.
        evidence[typ]=dict(total=len(ids),repos=dist(ids),excluded=len(active),excluded_repos=dist(active),historical_only=len(ids-active),remaining_repos=dist(ids-active),strict=len(ids-set(universe['prior_batch'])))
    save(D/'任务分布-12-21.json',evidence)
    for part,filename in [('.smoke-before','mechanism_before.json'),('.smoke','mechanism.json')]:
        summary=read(D/filename)
        audit=[]
        for row in summary['tasks']:
            k=row['id'];folder=D/part/k/'full'
            v=read(folder/'frozen.json') if (folder/'frozen.json').exists() else {}
            events=[read(f) for f in sorted(folder.glob('request*.json'))]
            counts=collections.Counter(s['label'] for s in v.get('states',{}).values())
            audit.append(dict(**row,repo=db[k]['repo'],labels=dict(counts),errors=[e['error'] for e in events if 'error' in e],
                              seconds=round(sum(e.get('seconds',0) for e in events),2),quarantined=len(v.get('explore',[]))))
        save(D/(part[1:]+'-audit.json'),audit)
    with (D/'内部机制逐题-12-21.csv').open('w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow('task repo matrix cases probes pairs calls seconds quarantined errors labels'.split())
        for a in audit:w.writerow([a.get(k,'') for k in 'id repo matrix cases probes pairs calls seconds quarantined errors labels'.split()])
if __name__=='__main__':record()
