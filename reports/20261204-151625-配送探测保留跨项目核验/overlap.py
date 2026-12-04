"""Count cart contents with a prior native observation under the same requirement."""
import csv,json
from pathlib import Path
root=Path(__file__).resolve().parent
source,=root.parent.glob('20261204-142855*')
def inputs(folder,i):
    cases=json.loads((folder/f'pred-{i:02}.json').read_text())['cases']
    return [(c['cheap'],c['expensive']) for c in cases]
with (root/'既有原生输入重叠-12-04.csv').open('w') as f:
    w=csv.writer(f,lineterminator='\n')
    w.writerow(['suite','stage','inputs_prev_native','inputs_total'])
    for i in range(1,7):
        known=set()
        for k in range(1,7):
            if k%2==i%2:
                known.update(inputs(source,k))
        for name,folder,j in [('probe',root/'probe',i),('without_response',root/'review',i),('with_response',root/'review',i+6)]:
            qs=inputs(folder,j)
            w.writerow([i,name,sum(q in known for q in qs),len(qs)])
