import json,csv,hashlib,subprocess,sys
from pathlib import Path
D=Path(__file__).resolve().parent
def load(f):return json.loads((D/f).read_text())
def check():
    ids=load('smoke_ids.json')
    dev=load('excluded_dev_tasks.json')
    assert len(set(ids))==len(ids)<=8 and set(ids)<=dev['directed'].keys()
    data=load('mechanism.json')
    tasks=data['tasks']
    assert [r['id'] for r in tasks]==ids
    assert all(r.get('calls',0)<=6 for r in tasks)
    n=len(ids);m=sum(r['matrix'] for r in tasks);p=sum(r['pairs']>0 for r in tasks)
    actual=all(x['local'] and x['extensions'] for r in load('imports.json') for x in r.values())
    assert data['passed']==(m>=.8*n and p>=.75*n and actual)
    pool=load('historical_pool.json')
    for side in ['SG','TE']:
        assert not set(pool[side])&(set(dev['directed'])|set(dev['unpaired']))
    subprocess.run([sys.executable,'check_no_overfit.py'],cwd=D,check=True)
    for stage in ['smoke_v1','smoke_v2']:
        subprocess.run([sys.executable,'check_no_overfit.py',stage+'/blindcourt'],cwd=D,check=True)
    for suffix in ['smoke','smoke-before']:
        rows=load(suffix+'-audit.json')
        assert [v['id'] for v in rows]==ids and all(v['calls']<=6 for v in rows)
        assert all(v['pairs']<=v['cases'] for v in rows)
    for side,v in load('任务分布-12-21.json').items():
        assert len(pool[side])==v['historical_only']==sum(v['remaining_repos'].values())
        assert v['total']==v['historical_only']+v['excluded'] and v['strict']==0
    if (D/'开发快照-12-21.txt').exists():
        subprocess.run(['sha256sum','--quiet','-c','开发快照-12-21.txt'],cwd=D,check=True)
    if (D/'冻结清单-12-21.txt').exists():
        subprocess.run(['sha256sum','--quiet','-c','冻结清单-12-21.txt'],cwd=D,check=True)
    print('smoke',n,'matrix',m,'pair',p,'eligible',data['passed'])
if __name__=='__main__':check()
