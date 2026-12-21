from pilot import *
from blindcourt import SpecGuidedAgent
from concurrent.futures import ProcessPoolExecutor
import traceback
def task(k):
    m='masked' if sg(k) else 'aware'
    b=Live(k,m)
    rt=IsolatedRuntime(lambda d:run(k,d),sg(k))
    rt.base_aware=not sg(k)
    code=draft(k,m)
    out=SpecGuidedAgent(b,sandbox=rt,max_steps=8).run(spec(k),initial_test_code=code)
    obj=out.to_dict()
    obj.update(draft=code,code=out.acceptance_suite,events=b.events)
    save(path(k)/(m+'-quick.json'),obj)
    stamp(k,out.metrics)
if __name__=='__main__':
    with ProcessPoolExecutor(6) as pool:list(pool.map(task,keys))
