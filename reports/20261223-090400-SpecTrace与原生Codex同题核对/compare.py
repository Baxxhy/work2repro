"""Join the two Gold-Ref runs by instance and spec ID."""
from pathlib import Path
import csv,statistics
here=Path(__file__).resolve().parent
root=here.parent
def read(path):
    return list(csv.DictReader(path.open(encoding="utf-8-sig")))
v5=root/"20261223-024629-SpecTrace通用需求生成复测"
ids=[tuple(l.split()) for l in (v5/"lite10.tsv").read_text().splitlines()]
old={r["id"]:r for r in read(next(root.glob("20261214-103831-*/逐题核验.csv")))}
now={(r["repo"],r["spec"]):r for r in read(v5/"tasks.csv") if r["group"]=="trace-gold"}
edges={r["id"]:r["edge"] for r in read(here/"native-edge.csv")}
assert len(ids)==len(now)==len(edges)==10
rows=[]
for instance,spec in ids:
    key=instance+"_"+spec
    name=instance.split(".")[0]
    assert old[key]["repo"]==name
    a=old[key]
    b=now[name,spec]
    rows.append([key,int(a["v_sound"]=="True"),int(b["faithful"]),int(a["v_det"]=="True"),
                 int(b["detect"]),int("True" in (a["v_gold"],a["v_cross"])),int(b["false_alarm"]),edges[key],b["edge"]])
    assert bool(edges[key])==bool(b["edge"])
with (here/"paired.csv").open("w") as f:
    w=csv.writer(f,lineterminator="\n")
    w.writerow("id native_sound trace_sound native_detection trace_detection native_fa trace_fa native_edge trace_edge".split())
    w.writerows(rows)
for i,name in [(1,"Codex"),(2,"SpecTrace")]:
    vals=[float(row[i+6]) for row in rows if row[i+6]]
    print(name,"n",len(rows),"sound/detection/false alarm",[sum(r[i+j] for r in rows) for j in [0,2,4]],"edge",statistics.mean(vals),"n",len(vals))
print("both",sum(r[1]*r[2] for r in rows),"native only",sum(r[1]>r[2] for r in rows),"trace only",sum(r[2]>r[1] for r in rows))
