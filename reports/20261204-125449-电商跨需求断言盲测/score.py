from decimal import Decimal
from pathlib import Path
import csv,json
p=Path(__file__).resolve().parent
cases=json.loads((p/"gold.json").read_text())
native=json.loads((p/"native.json").read_text())
rows=[]
for i,(case,n) in enumerate(zip(cases,native),1):
    assert n["index"]==i and n["path"]==case["path"]
    expect=[int(100*Decimal(s.replace("$","").replace(",",""))) for s in case["gold"]]
    pred=json.loads((p/f"pred-{i:02}.json").read_text())["cents"]
    assert len(expect)==len(pred)
    signed=sum(a==b for a,b in zip(expect,pred))
    magnitude=sum(abs(a)==abs(b) for a,b in zip(expect,pred))
    row=dict(id=i,path=case["path"],native=n["accepted"],fields=len(expect),signed=signed,magnitude=magnitude,exact=expect==pred,gold=expect,pred=pred)
    rows.append(row)
    print(i,row["native"],expect,pred)
assert len(rows)==12 and len(native)==len(cases)
with (p/"逐场景结果-12-04.csv").open("w") as f:
    w=csv.DictWriter(f,fieldnames=rows[0].keys(),lineterminator="\n");w.writeheader();w.writerows(rows)
for rs in [rows,[r for r in rows if r["native"]]]:
    print("N",len(rs),"exact",sum(r["exact"] for r in rs),"all_abs",sum(r["fields"]==r["magnitude"] for r in rs),"fields",sum(r["fields"] for r in rs),"signed",sum(r["signed"] for r in rs),"abs",sum(r["magnitude"] for r in rs))
