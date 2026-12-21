from ioenv import *
from backend import Budget
from blindcourt.agent import run
import time,traceback,concurrent.futures as cf

def context(k):
    if sg(k):return remote(k,'context')
    return json.loads(sp.check_output([sys.executable,'-B',str(D/'te_eval.py'),'--headers'],input=json.dumps({k:entries(k)}),text=True,timeout=300))
def execute(k,jobs):
    if sg(k):return remote(k,'probe',batch=jobs)['masked']
    return te(k,{name:dict(**packet,entries=entries(k),runner='pytest') for name,packet in jobs.items()})['base']
def trial(k,arm,smoke=False):
    root=D/('.smoke' if smoke else '.runs')/k
    folder=root/arm
    final=folder/'frozen.json'
    if final.exists():return read(final)
    f=root/'headers.json'
    if arm!='blackbox' and not f.exists():save(f,context(k))
    data=dict(requirement=db[k]['text'],entries=entries(k),contracts=read(f) if arm!='blackbox' else {})
    budget=Budget(folder)
    def invoke(jobs):
        key=hashlib.sha256(json.dumps(jobs,sort_keys=True).encode()).hexdigest()
        f=folder/(key+'.events')
        if not f.exists():save(f,execute(k,jobs))
        return read(f)
    start=time.time()
    result=run(budget,data,sg(k),invoke,arm,smoke)
    result.update(seconds=time.time()-start)
    save(final,result)
    return result
def smoke(k):
    try:
        res=trial(k,'full',True)
        flags=list(res['states'].values())
        pairs=sum(r['label']!='Unknown' for r in flags)
        a=dict(id=k,matrix=res['table']['complete'],delivered=bool(res['code']),probes=sum(x['mutations'] for x in flags),labels=[x['label'] for x in flags],cases=len(flags),pairs=pairs,calls=res['calls'])
    except Exception as e:
        traceback.print_exc()
        a=dict(id=k,matrix=False,pairs=0,cases=0,error=type(e).__name__)
    print(a,flush=True)
    return a
if __name__=='__main__':
    ids=read(D/'smoke_ids.json')
    assert len(ids)==len(set(ids))<=8 and set(ids)<=read(D/'excluded_dev_tasks.json')['directed'].keys()
    with cf.ProcessPoolExecutor(8) as pool:results=list(pool.map(smoke,ids))
    ok=all(x['local'] and x['extensions'] for r in read(D/'imports.json') for x in r.values()) and all(r.get('delivered') for r in results) and sum(r['matrix'] for r in results)>=7 and sum(r['pairs']>0 for r in results)>=.75*len(ids)
    save(D/'.initial_status.json',dict(tasks=results,passed=ok))
