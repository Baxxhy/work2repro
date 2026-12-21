from observe import *
from blindcourt.complex_cases import candidates
def warm_case(k):
    m="masked" if sg(k) else "aware"
    names=["target"] if sg(k) else sorted({ep.split(':')[-1].split('.')[-1] for ep in spec(k).entry_points})
    packet=dict(code=draft(k,m),sg=sg(k),w=None,observe=names)
    inputs=cached(k,packet).get("inputs",[])
    result=candidates(Live(k,m),spec(k),packet['code'],sg(k),inputs)
    stamp(k,len(result))
if __name__=='__main__':
    with ThreadPoolExecutor(8) as t:list(t.map(warm_case,keys))
