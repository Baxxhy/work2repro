from pathlib import Path
import csv
root=Path(__file__).resolve().parent
def score(path):
    with path.open() as f: rows=list(csv.DictReader(f))
    suites=[]
    for i in sorted({int(r['suite']) for r in rows}):
        sub=[r for r in rows if int(r['suite'])==i]
        ok=all(r['expected']==r['native'] and r['unique_suite']=='True' for r in sub)
        kills=''.join(str(int(ok and any(r['expected']!=r[k] for r in sub))) for k in ('counting_error','range_error','strict_error'))
        suites.append((ok,kills,{r['quantities'] for r in sub}))
    return suites
source,=root.parent.glob('20261204-144516*')
original=score(source/'原生回放-12-04.csv')
revised=score(root/'原生回放-12-04.csv')
assert len(original)==9 and len(revised)==18
with (root/'配对明细-12-04.csv').open('w') as f:
    w=csv.writer(f,lineterminator='\n')
    w.writerow(['suite','initial','review','review_with_feedback','review_valid','feedback_valid','review_changed_baskets','feedback_changed_baskets'])
    for i,(initial,review,feedback) in enumerate(zip(original,revised[:9],revised[9:]),1):
        w.writerow([i,initial[1],review[1],feedback[1],review[0],feedback[0],review[2]!=initial[2],feedback[2]!=initial[2]])
