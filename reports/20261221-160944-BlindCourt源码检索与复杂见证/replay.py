from generate import *
from blindcourt.runtime import IsolatedRuntime
def te(k,packet,score=False):
    raw=sp.check_output([sys.executable,'-B',str(D/'te_eval.py')]+(['--score'] if score else []),input=json.dumps({k:packet}),text=True,timeout=1800)
    return {side:x[k] for task,side,x in map(json.loads,raw.splitlines()) if task==k}
def run(k,payload):
    if sg(k):return remote(k,'probe',**payload)['masked']
    return te(k,{'check':payload})['base']['check']
def baseline(k,mode):
    b=Trial(k,'baseline',mode);s=spec(k)
    code=emit(b,s)
    data=dict(code=code,task='Self-review and improve this draft for missing required conditions, spurious errors and weak assertions. Return full Python only.')
    if mode=='aware':
        data['base']=run(k,dict(code=code))
    elif sg(k):
        data['masked']=run(k,dict(code=code,sg=True))
    final=emit(b,s,review=data)
    save(path(k)/(mode+'-baseline.json'),dict(code=final,draft=code,events=b.events))
    stamp(k,mode,'baseline',len(final))
def prep(k):
    start(k)
    for mode in (['masked'] if sg(k) else ['blackbox','aware']):
        try:baseline(k,mode)
        except Exception as e:stamp(k,'base err',str(e)[-220:])
if __name__=='__main__':
    with ThreadPoolExecutor(6) as pool:list(pool.map(prep,plan['smoke']))
