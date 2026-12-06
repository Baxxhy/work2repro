import csv,itertools,json
from pathlib import Path
p=Path(__file__).resolve().parent
with (p/'control-原生结果-12-06.csv').open() as f:
    rows=list(csv.DictReader(f))
versions=('1.4.4','1.5.0','1.5.1')
for r in rows:
    c=json.loads(r['input'])
    r['categorical']=c['kind']=='categorical'
    r['dims']=(r['categorical'],c['observed'],c['dropna'],None in c['keys'])
    r['violations']={v for v in versions if json.loads(r[v])!=json.loads(r['oracle'])}
def detects_all(s):
    return set.union(*(r['violations'] for r in s))==set(versions)
def pairwise(s,dims):
    return all(len({(r['dims'][a],r['dims'][b]) for r in s})==4 for a,b in itertools.combinations(dims,2))
whole=list(itertools.combinations(rows,4))
prioritized=list(itertools.combinations([r for r in rows if r['categorical']],4))
with (p/'有限选例对照-12-06.csv').open('w') as f:
    w=csv.writer(f,lineterminator='\n')
    w.writerow(['selector','size','detects_all_versions'])
    for label,group in [
        ('uniform_full_grid',whole),
        ('uniform_categorical_only',prioritized),
        ('pairwise_full_grid',[s for s in whole if pairwise(s,range(4))]),
        ('pairwise_categorical_only',[s for s in prioritized if pairwise(s,range(1,4))]),
    ]:
        w.writerow([label,len(group),sum(map(detects_all,group))])
