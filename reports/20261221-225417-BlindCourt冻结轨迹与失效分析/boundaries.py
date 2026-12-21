"""Offline truth tables over already frozen specifications. No target execution."""
from pathlib import Path
import ast,json,csv,itertools,collections
A=Path(__file__).resolve().parent
D=A.parent/'20261221-205933-BlindCourtV2结构扰动与295题配对'
def read(f):return json.loads(f.read_text())
def combinations(names):
    return [dict(zip(names,values)) for values in itertools.product([False,True],repeat=len(names))]
def predicate(s):
    def parse(n):
        if isinstance(n,ast.Constant) and isinstance(n.value,bool):return lambda x:n.value
        if isinstance(n,ast.Name):return lambda x:x[n.id]
        if isinstance(n,ast.UnaryOp) and isinstance(n.op,ast.Not):
            f=parse(n.operand)
            return lambda x:not f(x)
        if isinstance(n,ast.BoolOp):
            fs=list(map(parse,n.values))
            op=all if isinstance(n.op,ast.And) else any
            return lambda x:op(f(x) for f in fs)
        raise ValueError
    return parse(ast.parse(str(s),mode='eval').body)
def analyze(s):
    P,Q=list(s['P']),list(s['Q'])
    assert len(P)+len(Q)<=22
    dom,undef=predicate(s.get('dom','True')),predicate(s.get('undef','False'))
    clauses=[(predicate(c['pre']),predicate(c['post'])) for c in s['rules']]
    inputs=[x for x in combinations(P) if dom(x) and not undef(x)]
    outputs=combinations(Q)
    forced={}
    active=set()
    cache={}
    for x in inputs:
        acts=tuple(i for i,(a,b) in enumerate(clauses) if a(x))
        active.update(acts)
        if acts not in cache:
            ys=[q for q in outputs if all(clauses[i][1](q) for i in acts)]
            assert ys
            cache[acts]={k:ys[0][k] for k in Q if all(y[k]==ys[0][k] for y in ys)}
        forced[tuple(x.values())]=cache[acts]
    assert len(active)==len(clauses)
    both={q for q in Q if len({m[q] for m in forced.values() if q in m})==2}
    near=False
    for x,m in forced.items():
        for i in range(len(P)):
            other=forced.get(x[:i]+(not x[i],)+x[i+1:],{})
            if any(q in other and m[q]!=other[q] for q in m):near=True
    return len(inputs),int(bool(both)),int(near)
data=[]
for pair in read(A/'配对评分-12-21.json'):
    k=pair['id'];folder=D/'.runs'/k/'full'
    v=read(folder/'frozen.json')
    t=v['table'];s=v['spec'];h=v['history'][0]
    extra=analyze(s) if t['complete'] else ('','','')
    rows=t['rows']
    result=dict(id=k,dataset=pair['dataset'],repo=pair['repo'],complete=int(t['complete']),domain_size=extra[0],opposites=extra[1],one_flip=extra[2],paired=int(any(r['factor'] for r in rows)),initial_exit_zero=sum(r['label']=='Protected-F2P' and r['real'].get('error')==['SystemExit','0'] for r in h.values()),init_alert_lost=sum(r['label']=='Protected-F2P' and n not in pair['scores']['full']['draft'].get('f2p',[]) for n,r in h.items()),initial_errors=sum('target implementation withheld' in str(r['real'].get('error')) and r['label']=='Broken-Setup' for r in h.values()))
    if result['complete']:assert result['one_flip']>=result['paired']
    data.append(result)
with (A/'规约真值表核对-12-21.csv').open('w',encoding='utf-8-sig',newline='') as f:
    w=csv.DictWriter(f,list(data[0]),lineterminator='\n');w.writeheader();w.writerows(data)
for side in ['SG','TE']:
    g=[r for r in data if r['dataset']==side]
    print(side,collections.Counter((r['opposites'],r['one_flip'],r['paired']) for r in g),collections.Counter(r['repo'] for r in g if r['initial_exit_zero']),sum(r['initial_exit_zero'] for r in g),sum(r['initial_errors'] for r in g))
