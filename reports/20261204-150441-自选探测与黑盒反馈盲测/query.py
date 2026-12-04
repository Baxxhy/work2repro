import csv,json,sys
from pathlib import Path
root=Path(__file__).resolve().parent
# Use exactly the same pinned native shop and its independently checked conditions.
exec((root/'replay.py').read_text().split('# Witness for each error')[0])
w=csv.writer(sys.stdout,lineterminator='\n')
w.writerow(['suite','case','quantities','qualifies'])
for i in range(1,10):
    rows=json.loads((root/'probe'/f'pred-{i:02}.json').read_text())['cases']
    qs=[tuple(r[k] for k in 'ABCX') for r in rows]
    assert len(set(qs))==len(qs)==4
    for j,q in enumerate(qs,1):
        assert all(type(n) is int and 0<=n<=5 for n in q) and any(q)
        w.writerow([i,j,q,evaluate((i-1)%3,q)[0]])
