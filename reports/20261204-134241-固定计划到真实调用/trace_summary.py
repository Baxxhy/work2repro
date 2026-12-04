from pathlib import Path
import csv,json
p=Path(__file__).resolve().parent
raw=json.loads((p/'generated.json').read_text())
traced=json.loads((p/'trace.json').read_text())
def sig(r):
    return (r['name'],r['suite'],r['impl'],r['exit'],[(c['name'],c['status']) for c in r['cases']])
assert [sig(r) for r in raw]==[sig(r) for r in traced]
rows=[]
for ref in traced:
    if ref['impl']!='after':continue
    name=ref['name']; calls=ref['calls']
    assert calls
    row=dict(task=name,suite=ref['suite'],calls=len(calls),empty=sum(c['size']==0 for c in calls),unknown_size=sum(c['size'] is None for c in calls))
    if name=='split_before':
        row['zero_limit']=sum(c['maxsplit']==0 for c in calls)
        row['empty_zero']=sum(c['maxsplit']==0 and c['size']==0 for c in calls)
    if name=='all_unique':
        row['keys']=sorted(set(str(c['keytype'])+':'+str(c['keyname']) for c in calls))
    rows.append(row); print(row)
with (p/'真实调用摘要-12-04.csv').open('w') as f:
    w=csv.DictWriter(f,fieldnames=['task','suite','calls','empty','unknown_size','zero_limit','empty_zero','keys'],lineterminator='\n');w.writeheader();w.writerows(rows)
