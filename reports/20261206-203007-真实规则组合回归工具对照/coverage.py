"""Enumerate the fixed path grid, factoring only the declared three choices."""
import csv,itertools
from pathlib import Path
root=Path(__file__).resolve().parent
with (root/'全量回放-12-06.csv').open() as f:
    rows=[r for r in csv.DictReader(f) if r['phase']=='grid']
def coordinates(row):
    outer,inner,leaf=row['path'].split('/')
    return (outer=='node_modules',inner.startswith('.'),leaf.startswith('.'))
pairs=list(itertools.combinations(range(3),2))
def covered(suite,p):
    return len({tuple(coordinates(r)[j] for j in p) for r in suite})==4
def detects(suite):
    return any(r['before144']!=r['after144'] for r in suite)
suites=list(itertools.combinations(rows,4))
pairwise=[s for s in suites if all(covered(s,p) for p in pairs)]
with (root/'有限输入组合基准-12-06.csv').open('w') as f:
    writer=csv.writer(f,lineterminator='\n')
    writer.writerow(['selection','total','covers_bug'])
    writer.writerow(['all_four_without_replacement',len(suites),sum(map(detects,suites))])
    writer.writerow(['full_pairwise',len(pairwise),sum(map(detects,pairwise))])
    for s in pairwise:
        print('pairwise',detects(s),*[r['path'] for r in s])
