"""Check whether changing a condition changed the recorded behavior, irrespective of assertions."""
from plan import read
from collections import Counter
from diagnose import dump
rows=[]
raw=read('版本与观测-12-22.json')
for k,t in read('输入方案-12-22.json').items():
    if t['shared']:continue
    versions=('gold',k.split('_')[-1]) if '__' in k else ('head','base')
    for i,l in enumerate(t['log']):
        if l['mutation']==l['z3']:continue
        def obs(a):
            return tuple(raw[k]['arms'][a][v]['trace'].get(str(i),{}).get('digest') for v in versions)
        b,c=obs('mutation'),obs('z3')
        outcome='missing' if None in b+c else 'same' if b==c else 'different'
        rows.append(dict(id=k,slot=i,observations=outcome))
dump('改动前后观测比较-12-22.csv',rows)
print(Counter(r['observations'] for r in rows))
