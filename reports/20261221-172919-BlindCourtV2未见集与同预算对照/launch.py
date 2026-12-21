from driver import *
import random,fcntl

def verify():
    sp.run(['sha256sum','--quiet','-c','冻结清单-12-21.txt'],check=True,cwd=D)
    assert read(D/'mechanism.json')['passed']
    assert all(x['local'] and x['extensions'] for r in read(D/'imports.json') for x in r.values())
    sp.run([sys.executable,'check_no_overfit.py'],cwd=D,check=True)
    data=read(D/'cohort.json')
    ids=data['SG']+data['TE']
    exclusion=read(D/'excluded_dev_tasks.json')
    assert len(ids)==len(set(ids)) and not set(ids).intersection(exclusion['directed'],) and not set(ids).intersection(exclusion['unpaired'])
    if data['protocol']=='unseen':assert not set(ids).intersection(exclusion['prior_batch'])
    else:assert data['protocol']=='historical-approved'
    for name,n in [('SG',13),('TE',100)]:
        group=data[name][:100]
        assert len(group)==100 and all(sg(k)==(name=='SG') for k in group)
        assert len(set(db[k]['repo'] for k in group))>=data.get('approved_minimum',{}).get(name,n)
    return data

def task(pair):
    k,extra=pair
    folder=D/'.runs'/k
    folder.mkdir(parents=True,exist_ok=True)
    with (folder/'task.lock').open('w') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        if (folder/'paired.json').exists():return
        arms=['full','codex']+(['blackbox','no_matrix','no_probe','no_ledger'] if extra else [])
        random.Random(k).shuffle(arms)
        try:
            for arm in arms:trial(k,arm)
            from score import grade
            grade(k,arms)
            print('paired',k,flush=True)
        except Exception as exc:
            print('pending',k,type(exc).__name__,flush=True)
            (folder/'failure.txt').write_text(traceback.format_exc())

if __name__=='__main__':
    cohort=verify()
    with cf.ProcessPoolExecutor(int(os.getenv('WORKERS','6'))) as pool:
        for a,b in [(0,100),(100,None)]:
            if a and '--rest' not in sys.argv:break
            tasks=[(k,k in cohort['TE'][:50]) for name in ('SG','TE') for k in cohort[name][a:b]]
            random.Random(20261221).shuffle(tasks)
            list(pool.map(task,tasks))
            if any(not (D/'.runs'/k/'paired.json').exists() for k,_ in tasks):raise SystemExit('missing pairs')
