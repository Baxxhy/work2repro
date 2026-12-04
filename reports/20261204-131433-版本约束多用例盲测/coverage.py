import csv
from pathlib import Path
p=Path(__file__).resolve().parent
rows=list(csv.DictReader((p/'逐例结果-12-04.csv').open()))
for i in range(1,10):
    rs=[r for r in rows if r['suite']==str(i)]
    differences=[[j for j,r in enumerate(rs,1) if r['reference']!=r[v]] for v in ('variant1','variant2')]
    errors=[r for r in rs if r['reference']!=r['expected']]
    print(i,'earliest distinguishing case per variant:',[min(x,default=None) for x in differences],'errors:',errors)
