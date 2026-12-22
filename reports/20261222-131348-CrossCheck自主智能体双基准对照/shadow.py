"""Post-hoc diagnostic only. No additional model calls or edits, never used for scores."""
from confront import *
import time
def probe(job):
    k,d=job
    parent=Path('.runs',k,str(d))
    dest=Path('.diagnostic',k,str(d))
    if (dest/'offline.json').exists():return
    info=read(parent/'draft.json')
    answer=read(parent/'1/final.json').get('independent',{}).get('answers') or {}
    if not isinstance(answer,dict):answer={}
    v=blind(info)
    raw={i:a for i,a in answer.items() if i in v['observations'] and isinstance(a,dict) and 'good' in a}
    held=pool(v,raw)
    # For this exploratory analysis alone, omit the literal quote test.
    free=pool(dict(v,task={'text':'UNFILTERED'}),{i:dict(a,quote='UNFILTERED') for i,a in raw.items()})
    def check(info):
        return replay(info,run(k,dest,info['code'],free)) if free else []
    rows=check(info)
    after={}
    for b in ['0','1']:
        post=read(parent/b/'final.json')
        previous=blind(info)['observations']
        same={key for key,s in blind(post)['observations'].items() if previous.get(key)==s}
        after[b]=[r for r in (check(post) if same and rows else []) if r['key'] in same]
    save(dest/'offline.json',dict(keys=len(v['observations']),proposed=len(raw),anchored=len(held),unfiltered=len(free),before=rows,after=after))
    print(k,d,len(rows),flush=True)
if __name__=='__main__':
    todo=jobs()
    while todo:
        ready=[(k,d) for k,d in todo if Path('.runs',k,'locked.json').exists()]
        with cf.ThreadPoolExecutor(3) as ex:list(ex.map(probe,ready))
        for t in ready:todo.remove(t)
        if todo:time.sleep(10)
