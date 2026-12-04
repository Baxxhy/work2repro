import csv,json
from pathlib import Path
root=Path(__file__).resolve().parent
rows=[]
for group,file in [("普通","real-execution.json"),("针对性提醒","hint-execution.json")]:
    pairs={}
    for r in json.loads((root/file).read_text()): pairs.setdefault(r['name'],{})[r['mode']]=r
    for name,values in pairs.items():
        a,b=values['reference'],values['gross']
        if group=="针对性提醒" and name in ("translated","threshold_only"):continue
        reduced=a["price"]*80
        assert a["actual_cents"] == reduced - (1000 if reduced >= 100*a["minimum"] else 0)
        assert b["actual_cents"] == reduced - (1000 if a["price"] >= a["minimum"] else 0)
        assert (a["actual_cents"]!=b["actual_cents"]) == (reduced < 100*a["minimum"] <= 100*a["price"])
        rows.append([group,name,a['price'],a['minimum'],a['total'],a['actual_cents']/100,b['actual_cents']/100,int(a['passed']),int(a['actual_cents']!=b['actual_cents']),int(a['passed'] and not b['passed'])])
with (root/'金额与商城实收-12-04.csv').open('w') as f:
    w=csv.writer(f,lineterminator='\n')
    w.writerow(['提示','样本','原价','门槛','预期实付','正确版实付','折前判断版实付','正确版通过','两版结果不同','有效检出']);w.writerows(rows)
for g in ["draw-","hint-"]:
    subset=[r for r in rows if r[1].startswith(g)]
    print(g,len(subset), len(set((r[2],r[3]) for r in subset)),*(sum(r[i] for r in subset) for i in [-3,-2,-1]))
