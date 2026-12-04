from pathlib import Path
import json,csv
d=Path(__file__).resolve().parent
rows=[]
for i in range(8):
    p=d/f'pred-{i+1:02}.json'
    data=json.loads(p.read_text()) if p.exists() else {}
    j=i%4
    exp=[0,0,7000,7200][j]
    alt=[0,0,7200,7000][j]
    rows.append(dict(arm='given',id=i+1,price=[5,5,100,100][j],expected=exp,swapped=alt,generated=data.get('cents'),correct=data.get('cents')==[exp],distinguishes=exp!=alt))
for i in range(1,5):
    data=json.loads((d/f'choice-{i:02}.json').read_text())
    price=data['price_dollars']
    assert type(price) is int and price>0
    exp=max(0,80*price-1000)
    alt=max(0,price-10)*80
    rows.append(dict(arm='chosen',id=i,price=price,expected=exp,swapped=alt,generated=data['expected_cents'],correct=data['expected_cents']==exp,distinguishes=exp!=alt))
with (d/'场景与判据对照-12-04.csv').open('w') as f:
    w=csv.DictWriter(f,fieldnames=rows[0],lineterminator='\n');w.writeheader();w.writerows(rows)
for row in rows:print(row)
