"""Freeze the held-out comparison. Never read evaluation outputs during generation."""
from concurrent.futures import ProcessPoolExecutor
import random
from pilot import *
from blindcourt import SpecGuidedAgent
from score import sg_metrics,te_metrics

def select():
    rng=random.Random(12211609)
    chosen=[]
    for side in (True,False):
        pool=sorted(k for k in db if sg(k)==side and k not in keys+plan['contest']+plan['smoke'])
        rng.shuffle(pool)
        picked=[]
        seen=set()
        for k in pool:
            if db[k]['repo'] not in seen:
                picked.append(k)
                seen.add(db[k]['repo'])
        chosen.extend((picked+[k for k in pool if k not in picked])[:15])
    return chosen

class Backend(Trial):
    build_blind_epistemic_partition=CodexCLIBackend.build_blind_epistemic_partition
    def __init__(self,k,arm):
        super().__init__(k,arm,"masked" if sg(k) else "aware")
        self.sg=sg(k)
        if self.sg:self.masked_context=context(k)

def compare(k):
    folder=path(k)
    def replay(d):
        f=folder/(hashlib.sha256(json.dumps(d,sort_keys=True).encode()).hexdigest()+".runtime")
        if not f.exists():save(f,run(k,d))
        return read(f)
    startfile=folder/'common.json'
    if not startfile.exists():
        b=Backend(k,'common')
        draft=emit(b,spec(k))
        save(startfile,dict(code=draft,events=b.events))
    draft=read(startfile)['code']
    stamp('initial',k,len(draft))
    base=folder/'self.json'
    if not base.exists():
        b=Backend(k,'self')
        state=replay(dict(sg=sg(k),code=draft))
        detail=str(state.get('collection',[]))+str([x[1] for x in state.get('items',{}).values() if x[0]!='pass'])
        excerpts=replay(dict(sg=sg(k),source_request=dict(entries=spec(k).entry_points,frames=state.get("frames",[]),errors=detail)))
        review=dict(code=draft,observations=state,repository=excerpts,task="Self-review and improve the test module. Correct unsupported requirements, broken calls and weak assertions. Preserve meaningful tests. Execution is masked or buggy and is not ground truth.")
        try:final=emit(b,spec(k),review=review)
        except (SyntaxError,ValueError,RuntimeError,sp.SubprocessError):final=draft
        save(base,dict(code=final,events=b.events))
    full=folder/'agent.json'
    if not full.exists():
        b=Backend(k,'agent')
        rt=IsolatedRuntime(replay,sg(k));rt.base_aware=not sg(k)
        result=SpecGuidedAgent(b,sandbox=rt,max_steps=8).run(spec(k),initial_test_code=draft)
        save(full,dict(code=result.acceptance_suite,events=b.events,audit=result.to_dict()))
    stamp('frozen',k)
    scorefile=folder/'formal.grade'
    results={}
    cache={}
    for arm,file in [('common',startfile),('self',base),('agent',full)]:
        trial=read(file);code=trial['code']
        if code not in cache:
            if not code:metrics=dict(strict=0,eligible=0,hit=0)
            elif sg(k):metrics=sg_metrics(remote(k,'score',sg=True,code=code),k)
            else:metrics=te_metrics(te(k,{'result':dict(code=code)},True),'result')
            cache[code]=metrics
        results[arm]=dict(**cache[code],calls=len(trial['events']))
    save(scorefile,results)
    stamp('scored',k)

def attempt(k):
    try:compare(k)
    except Exception as exc:
        stamp('error',k,type(exc).__name__,str(exc)[-180:])

if __name__=='__main__':
    gate=read(D/'双向核验准入结果-12-21.json')
    assert gate['go'] and gate['kept']==12 and gate['probed']>=3
    assert read(D/'正式对照抽样-12-21.json')==select()
    assert len(select())==len(set(select()))==30
    with ProcessPoolExecutor(8) as p:list(p.map(attempt,select()))
    stamp('done',sum((path(k)/'formal.grade').exists() for k in select()))
