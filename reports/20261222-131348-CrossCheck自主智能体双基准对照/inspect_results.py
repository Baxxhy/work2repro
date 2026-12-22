"""Condensed task audit for the report."""
from compare import metric
from export import export
from plan import read,Path
from collections import Counter
for label in ['SG','TE']:
    parts=[]
    for p in Path('.scores').glob('*.json'):
        k=p.stem
        if ('__' in k)!=(label=='SG'):continue
        d=export(k)
        rows={a:metric(k,d,a) for a in d['arms']}
        parts.append(rows)
        good=[a for a,r in rows.items() if r['strict']]
        if good:print(k,good)
    for a in ['00','10','01','11','seed0','seed1']:
        group=[r[a] for r in parts]
        print(label,a,len(group),'strict hit clean eligible n',*(sum(r[s] for r in group) for s in ['strict','hit','clean','eligible','n']),'tasks contrasts observed checked cross escape',*(sum(bool(r[s]) for r in group) for s in ['pairs','obs','check','cross','escaped']))
