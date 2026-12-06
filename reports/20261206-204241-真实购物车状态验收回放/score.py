import csv,itertools,json
from pathlib import Path
root=Path(__file__).resolve().parent
names=('open','saved','guest')
def version(file):
    with (root/file).open() as f:
        return {tuple(r[k]=='True' for k in names):json.loads(r['actual']) for r in csv.DictReader(f)}
normal=version('修复版固定回放-12-06.csv')
bug=version('缺陷版固定回放-12-06.csv')
assert len(normal)==len(bug)==8
deltas={k for k in normal if normal[k]!=bug[k]}
def coverage4(states):
    return all(len({(s[i],s[j]) for s in states})==4 for i,j in itertools.combinations(range(3),2))
suites=list(itertools.combinations(normal,4))
pairs=[s for s in suites if coverage4(s)]
print('states',len(normal),'distinguishing',len(deltas))
print('uniform four',len(suites),sum(bool(set(s)&deltas) for s in suites))
print('pairwise four',len(pairs),sum(bool(set(s)&deltas) for s in pairs))
with (root/'模型套件验收-12-06.csv').open('w') as f, (root/'生成用例逐条-12-06.csv').open('w') as g:
    w=csv.writer(f,lineterminator='\n')
    a=csv.writer(g,lineterminator='\n')
    w.writerow(['suite','arm','distinct','normal','bug','has_distinguishing_input','valid_kills'])
    a.writerow(['suite','case',*names,'expected','fixed','bug'])
    for i in range(1,7):
        cases=json.loads((root/f'pred-{i:02}.json').read_text())['cases']
        assert len(cases)==4
        states=[]
        correct=wrong=0
        for j,c in enumerate(cases,1):
            k=tuple(c[n] for n in names)
            assert all(type(v) is bool for v in k)
            states.append(k)
            e=c['expected']
            correct+=normal[k]==e
            wrong+=bug[k]==e
            a.writerow([i,j,*k,json.dumps(e),json.dumps(normal[k]),json.dumps(bug[k])])
        n=len(set(states))
        w.writerow([i,'direct' if i%2 else 'states',n,correct,wrong,bool(set(states)&deltas),n==4 and correct==4 and wrong<4])
