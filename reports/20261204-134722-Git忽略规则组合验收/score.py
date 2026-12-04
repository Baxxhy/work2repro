import csv,itertools,json
from pathlib import Path
p=Path(__file__).resolve().parent
keys=('tracked','parent','exception')
rows={tuple(r[k]=='True' for k in keys):r for r in csv.DictReader((p/'真实状态-12-04.csv').open())}
def score(cs):
    pairs={(i,j,c[i],c[j]) for c in cs for i,j in itertools.combinations(range(3),2)}
    kills=[any(rows[c]['reference']!=rows[c][key] for c in cs) for key in ('always_parent','always_children')]
    return len(pairs),*kills
def write(name,records):
    with (p/name).open('w') as f:
        w=csv.DictWriter(f,fieldnames=records[0],lineterminator='\n');w.writeheader();w.writerows(records)
allsets=[]
for n in range(1,9):
    for cs in itertools.combinations(rows,n):
        pairs,a,b=score(cs)
        allsets.append(dict(size=n,cells=' '.join(''.join(str(int(k)) for k in c) for c in cs),pairs=pairs,detect_parent=a,detect_children=b))
write('组合穷举-12-04.csv',allsets)
for n in (4,5,6,7,8):
    full=[r for r in allsets if r['size']==n and r['pairs']==12]
    print('size',n,'full',len(full),'both',sum(r['detect_parent'] and r['detect_children'] for r in full))
if not (p/'pred-06.json').exists():quit()
suites=[]
for i in range(1,7):
    cases=json.loads((p/f'pred-{i:02}.json').read_text())['cases']
    assert all(all(type(c[k]) is bool for k in keys) for c in cases)
    cs=[tuple(c[k] for k in keys) for c in cases]
    pairs,a,b=score(cs)
    ok=sum(c['expected']==rows[k]['reference'] for c,k in zip(cases,cs))
    valid=len(cases)==len(set(cs))==4 and ok==len(cases)
    suites.append(dict(suite=i,arm='direct' if i%2 else 'pairwise',number=len(cs),unique=len(set(cs)),pairs=pairs,correct=ok,valid=valid,detect_parent=valid and a,detect_children=valid and b,cells=' '.join(''.join(str(int(k)) for k in c) for c in cs)))
print(*suites,sep='\n')
write('盲测逐套-12-04.csv',suites)
