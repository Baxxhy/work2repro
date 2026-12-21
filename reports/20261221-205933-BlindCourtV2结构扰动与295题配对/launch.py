from driver import *
import random,fcntl
from score import grade

def verify():
    sp.run(['sha256sum','--quiet','-c','冻结清单-12-21.txt'],check=True,cwd=D)
    assert read(D/'mechanism.json')['passed']
    assert hashlib.sha256((D/'.public.json').read_bytes()).hexdigest()==read(D/'mechanism.json')['public_hash']
    assert all(x['local'] and x['extensions'] for r in read(D/'imports.json') for x in r.values())
    sp.run([sys.executable,'check_no_overfit.py'],cwd=D,check=True)
    data=read(D/'cohort.json')
    ids=data['SG']+data['TE']
    exclusion=read(D/'excluded_dev_tasks.json')
    assert len(ids)==len(set(ids))==295 and not set(ids)&(set(exclusion['directed'])|set(exclusion['unpaired']))
    assert len(data['extra'])==len(set(data['extra']))==60
    for name,n,m in [('SG',113,10),('TE',182,83)]:
        group=data[name]
        assert group==read(D/'historical_pool.json')[name] and len(group)==n
        assert len(set(db[k]['repo'] for k in group))==m
        assert len(set(group)&set(data['extra']))==30
    return data

def task(job):
    k,arm,arms=job
    folder=D/'.runs'/k
    folder.mkdir(parents=True,exist_ok=True)
    with (folder/(arm+'.lock')).open('w') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        if (folder/'paired.json').exists():return
        try:
            if arm!='score':trial(k,arm)
            if all((folder/a/'frozen.json').exists() for a in arms):
                with (folder/'judge.lock').open('w') as judge:
                    fcntl.flock(judge,fcntl.LOCK_EX)
                    if not (folder/'paired.json').exists():
                        grade(k,arms)
                        print('paired',k,flush=True)
        except Exception as exc:
            print('pending',k,arm,type(exc).__name__,flush=True)
            (folder/(arm+'.failure')).write_text(traceback.format_exc())

if __name__=='__main__':
    cohort=verify()
    for attempt in range(3):
        jobs=[]
        ids=cohort['SG']+cohort['TE']
        random.Random(20261221).shuffle(ids)
        for k in ids:
            root=D/'.runs'/k
            if (root/'paired.json').exists():continue
            arms=['full','codex']+(['blackbox','no_matrix','no_runtime','no_ledger'] if k in cohort['extra'] else [])
            random.Random(k).shuffle(arms)
            for a in [a for a in arms if not (root/a/'frozen.json').exists()] or ['score']:
                jobs.append((k,a,arms))
        if not jobs:break
        print('scheduled',len(jobs),flush=True)
        with cf.ProcessPoolExecutor(int(os.getenv('WORKERS','54'))) as pool:list(pool.map(task,jobs))
    print('complete',sum((D/'.runs'/k/'paired.json').exists() for k in ids))
