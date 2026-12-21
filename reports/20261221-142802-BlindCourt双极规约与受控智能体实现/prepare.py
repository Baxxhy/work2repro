from pathlib import Path
import json,hashlib,random
D=Path(__file__).resolve().parent
T=D.parent.parent/'benchmarks/testexplora-local'
def read(f):return json.loads(Path(f).read_text())
def build():
    db=read(D/'.sg.json')
    for k,entries in read(D/'.entry.json').items():db[k]['entries']=entries
    assert len(db)==291
    for row in read(T/'lite517/merged.json'):
        k=row['task'];src=T/'out'/k
        db[k]=dict(text=(src/'prompt.txt').read_text().partition('## Test Entry Points')[2].partition('## Requirements for the generated unit tests')[0].strip(),repo=row['repo'],entries=read(src/'meta.json')['entries'])
    assert len(db)==808
    return db
def plan(db):
    randomizer=random.Random(12211428)
    pilot=[next(k for k in db if sub in k and k.endswith(end)) for sub,end in [('test_backend_registry','S41'),('test_deprecated_fields','S18'),('test_plot.','S41')]]+['0339-008','0007-000','0008-001']
    groups=[]
    for sg in (True,False):
        pool=sorted(k for k in db if ("__" in k)==sg and k not in pilot)
        randomizer.shuffle(pool)
        used=set();chosen=[]
        for k in pool:
            if db[k]['repo'] not in used:chosen.append(k);used.add(db[k]['repo'])
        groups.extend((chosen+[k for k in pool if k not in chosen])[:15])
    return dict(smoke=pilot,contest=groups,full=sorted(db),model='gpt-6-luna',steps=16,max_calls=22,arms=['baseline','workflow','no_fid','no_positive','no_blind','no_rollback','full'])
if __name__=='__main__':
    db=build()
    (D/'.public.json').write_text(json.dumps(db))
    (D/'plan.json').write_text(json.dumps(plan(db),indent=2)+'\n')
