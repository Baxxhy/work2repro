from launch import *
cohort=verify()
jobs=[]
for folder in (D/'.runs').iterdir():
    k=folder.name
    if (folder/'paired.json').exists() or not list(folder.glob('*.failure')):continue
    arms=['full','codex']+(['blackbox','no_matrix','no_runtime','no_ledger'] if k in cohort['extra'] else [])
    random.Random(k).shuffle(arms)
    missing=[a for a in arms if not (folder/a/'frozen.json').exists()]
    for a in missing or ['score']:
        if a=='score' or (folder/(a+'.failure')).exists():jobs.append((k,a,arms))
print('retry',len(jobs),flush=True)
with cf.ProcessPoolExecutor(6) as p:list(p.map(task,jobs))
