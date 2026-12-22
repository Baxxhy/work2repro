"""After scoring, measure existing plans against unmodified B0 and D1 outputs."""
from relations import *
from results import write
def compare(k):
    p=Path('.runs',k)
    r=read(p/'D1'/'plan.json')['relations']
    if not r:return []
    links=[]
    for a in ['B0','D1','Full']:
        e=Repo(k,Path('.compare',k,a))
        try:
            t=observe(k,e,(p/a/'final.py').read_text())
            save(e.folder/'trace.json',t)
            links.append(join(r,t))
        finally:e.cleanup()
    return [dict(task=k,id=row['id'],quoted=int(row['quoted']),kind=row['kind'],**{a:len(g[i]['bindings']) for a,g in zip(['B0','D1','Full'],links)},D1_distinct=sum(x['raw_equal'] is False for x in links[1][i]['bindings']),D1_equal=sum(x['raw_equal'] is True for x in links[1][i]['bindings'])) for i,row in enumerate(r)]
if __name__=='__main__':
    check()
    with cf.ThreadPoolExecutor(6) as ex:out=sum(ex.map(compare,keys),[])
    write('同场景核对',out)
    print([r for r in out if r['D1'] and not r['B0']])
