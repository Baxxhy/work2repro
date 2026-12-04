from decimal import Decimal
from pathlib import Path
import json,csv
d=Path(__file__).resolve().parent
rows=[]
for i,c in enumerate(json.loads((d/'gold.json').read_text()),1):
    gold=[int(100*Decimal(s.replace('$','').replace(',',''))) for s in c['gold']]
    row={'id':i,'feature':c['path'],'gold':gold}
    for arm in ('pred','fresh','review'):
        arr=json.loads((d/f'{arm}-{i:02}.json').read_text())['cents']
        row[arm]=arr
        row[arm+'_ok']=arr==gold
        row[arm+'_fields']=sum(a==b for a,b in zip(arr,gold))
    rows.append(row)
with (d/'逐项自查对照-12-04.csv').open('w') as f:
    w=csv.DictWriter(f,fieldnames=rows[0],lineterminator='\n');w.writeheader();w.writerows(rows)
for arm in ('pred','fresh','review'):
    print(arm,sum(r[arm+'_ok'] for r in rows),sum(r[arm+'_fields'] for r in rows),'wrong',[(r['id'],r[arm],r['gold']) for r in rows if not r[arm+'_ok']])
