"""Compare public metadata only, do not use previous outcomes."""
import os,json,hashlib
from pathlib import Path
from plan import read,save

def export():
    previous=read(Path(os.environ['PRE'],'.cache/input.json'))
    latest=read('.cache/input.json')
    def row(t):
        return dict(bench=t['benchmark'],repo=t['repo'],entry=t['entries'],
                    doc=hashlib.sha256(" ".join(t['text'].split()).encode()).hexdigest())
    save('公开任务交集-12-22.json',{tag:{k:row(t) for k,t in batch.items()} for tag,batch in [('last',previous),('current',latest)]})

def report():
    refs=read('公开任务交集-12-22.json')
    excluded=read('排除来源-12-22.json')
    for name in ('SG','TE'):
        now={k:v for k,v in refs['current'].items() if v['bench']==name}
        prior=[x for x in refs['last'].values() if x['bench']==name]
        print(name,'tasks',len(now),'repos',len({t['repo'] for t in now.values()}))
        for tag,ids in excluded.items():print('ID overlap',tag,len(set(now)&set(ids)))
        print('same repository vs last',sum(any(x['repo']==t['repo'] for x in prior) for t in now.values()))
        print('shared entry vs last',sum(any(x['repo']==t['repo'] and set(t['entry'])&set(x['entry']) for x in prior) for t in now.values()))
        print('same doc vs last',sum(any(x['doc']==t['doc'] for x in prior) for t in now.values()))
        print('unique docs within batch',len({t['doc'] for t in now.values()}))
if __name__=='__main__':
    if not Path('公开任务交集-12-22.json').exists():export()
    report()
