from pilot import *
from blindcourt import SpecGuidedAgent
from concurrent.futures import ProcessPoolExecutor
import traceback
def task(k):
    m='masked' if sg(k) else 'aware'
    b=Live(k,m)
    if sg(k):b.masked_context=read(old/".work"/k/"context.json")
    def replay_cached(payload):
        f=path(k)/(hashlib.sha256(json.dumps(payload,sort_keys=True).encode()).hexdigest()+".runtime")
        if not f.exists():save(f,run(k,payload))
        return read(f)
    rt=IsolatedRuntime(replay_cached,sg(k))
    rt.base_aware=not sg(k)
    code=draft(k,m)
    out=SpecGuidedAgent(b,sandbox=rt,max_steps=8).run(spec(k),initial_test_code=code)
    obj=out.to_dict()
    obj.update(draft=code,code=out.acceptance_suite,events=b.events)
    save(path(k)/(m+'-second.json'),obj)
    stamp(k,out.metrics)
if __name__=='__main__':
    with ProcessPoolExecutor(11) as pool:list(pool.map(task,keys))
