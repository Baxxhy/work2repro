from itertools import combinations
from pathlib import Path
import ast,csv,json
root=Path(__file__).resolve().parent
def directory(prefix):
    folder,=root.parent.glob(prefix+'*')
    return folder
def read_csv(path):
    with path.open() as stream:
        return list(csv.DictReader(stream))
def oscar(prefix):
    suites={}
    for r in read_csv(directory(prefix)/'原生回放-12-04.csv'):
        key=(ast.literal_eval(r['quantities']),r['expected'])
        ok=r['native']==r['expected']
        mask=sum(1<<i for i,k in enumerate(('counting_error','range_error','strict_error')) if ok and r[k]!=r['expected'])
        suites.setdefault(int(r['suite']),{})[key]=(ok,mask)
    return suites
def sylius(prefix,initial):
    folder=directory(prefix)
    raw=json.loads((folder/('原生逐例结果-12-04.json' if initial else '原生执行-12-04.json')).read_text())
    fails={k:set(map(tuple,v['failed_ids'])) for k,v in raw.items()}
    suites={}
    for i in range(1,7 if initial else 13):
        f=(folder if initial else folder/'review')/f'pred-{i:02}.json'
        cases=json.loads(f.read_text())['cases']
        for j,c in enumerate(cases,1):
            value=tuple(sorted(c['methods'])) if 'methods' in c else c['fee_cents']
            key=((c['cheap'],c['expensive']),value)
            ok=(i,j) not in fails['normal']
            suites.setdefault(i,{})[key]=(ok,int(ok and (i,j) in fails['strict']))
    return suites
def evaluate(data,selection):
    mask=0
    for k in selection:
        ok,hit=data[k]
        if not ok:
            return -1
        mask|=hit
    return mask
records=json.loads((root/'index.json').read_text())
tables={'Oscar':(oscar('20261204-144516'),oscar('20261204-150441'),9),'Sylius':(sylius('20261204-142855',True),sylius('20261204-151625',False),6)}
def key(project,c):
    if project=='Oscar':return tuple(c[k] for k in 'ABCX'),str(c['qualifies'])
    return (c['cheap'],c['expensive']),tuple(sorted(c['methods'])) if 'methods' in c else c['fee_cents']
with (root/'盲选逐套评分-12-04.csv').open('w') as f:
    w=csv.writer(f,lineterminator='\n')
    w.writerow(['project','arm','suite','job','target','valid_choices','feasible_choices','final','model','chosen_ids','wellformed','first_distinct_four'])
    for r in records:
        proj=r['project']; a,b,n=tables[proj]; i=r['suite']; arm=r['arm']
        final=b[i+arm*n]; pool=a[i]|final; opts=[key(proj,c) for c in r['options']]
        assert len(opts)==len(pool) and set(opts)==set(pool)
        choices=[x for x in combinations(opts,4) if len({k[0] for k in x})==4]
        target=0
        for ok,v in pool.values():target|=v
        feasible=sum(evaluate(pool,x)==target for x in choices)
        job=r['job']
        ids=json.loads((root/f'pred-{job:02}.json').read_text())['cases'] if job else [1,2,3,4]
        ids=[int(j) if isinstance(j,str) and j.isascii() and j.isdecimal() else j for j in ids]
        wellformed=len(ids)==4 and all(type(j) is int and 1<=j<=len(opts) for j in ids) and len({opts[j-1][0] for j in ids})==4
        model=evaluate(pool,[opts[j-1] for j in ids]) if wellformed else -2
        first=[]
        for k in opts:
            if k[0] not in [v[0] for v in first]:first.append(k)
            if len(first)==4:break
        w.writerow([proj,arm,i,job,target,len(choices),feasible,evaluate(pool,final),model,ids,int(wellformed),evaluate(pool,first)])
