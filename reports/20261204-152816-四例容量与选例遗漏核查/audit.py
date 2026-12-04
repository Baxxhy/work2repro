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
with (root/'四例组合枚举-12-04.csv').open('w') as stream:
    w=csv.writer(stream,lineterminator='\n')
    w.writerow(['project','condition','suite','initial_mask','final_mask','available_mask','valid_four_best_hits','full_four_choices','all_four_choices','original_witness_lost','recoverable_lost_witness','winner_example'])
    for name,start,end,n in [('Oscar',oscar('20261204-144516'),oscar('20261204-150441'),9),('Sylius',sylius('20261204-142855',True),sylius('20261204-151625',False),6)]:
        for offset,label in [(0,'仅查询输入'),(n,'含查询响应')]:
            for i in range(1,n+1):
                a,b=start[i],end[offset+i]
                assert len(a)==len(b)==4 and all(a[k]==b[k] for k in a.keys()&b.keys())
                pool=a|b
                target=0
                orig=0
                last=0
                for data in [a,b]:
                    hits=0
                    for ok,m in data.values():
                        hits|=m
                    if data is a:orig=hits
                    else:last=hits
                    target|=hits
                options=[s for s in combinations(pool,4) if len({k[0] for k in s})==4]
                values=[evaluate(pool,s) for s in options]
                best=max((v.bit_count() for v in values if v>=0),default=-1)
                full=sum(v==target for v in values)
                example=options[values.index(target)] if full else ()
                lost=orig&~last
                w.writerow([name,label,i,evaluate(a,a),evaluate(b,b),target,best,full,len(options),lost,int(bool(lost) and full>0),str(example)])
