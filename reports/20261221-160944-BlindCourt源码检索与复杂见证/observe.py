from pilot import *
def cached(k,payload):
    f=path(k)/(hashlib.sha256(json.dumps(payload,sort_keys=True).encode()).hexdigest()+".runtime")
    if not f.exists():save(f,run(k,payload))
    return read(f)
def observe(k):
    m="masked" if sg(k) else "aware"
    s=spec(k)
    names=["target"] if sg(k) else sorted({ep.split(':')[-1].split('.')[-1] for ep in s.entry_points})
    data=cached(k,dict(code=draft(k,m),sg=sg(k),w=None,observe=names))
    stamp(k,len(data.get("inputs",[])),str(data.get("collection"))[:90])
if __name__=="__main__":
    with ThreadPoolExecutor(8) as t:list(t.map(observe,keys))
