"""Three version comparison anchored on the original twenty reference conditions."""
import csv
from statistics import mean
from collections import Counter
from verify import D, data

folders=[D.parent/"20261222-234628-SpecTrace双参考十题",D.parent/"20261223-005525-SpecTrace行为激活与双向反例",D]
index=lambda row:(row["group"],row["repo"],row["spec"])
def status(t):
    if not t["sha256"]:return "缺失"
    if "infra_error" in (t["gold"],t["mutant"]):return "损坏"
    if int(t["faithful"]):return "忠实"
    if int(t["false_alarm"]):return "误检" if int(t["detect"]) else "误报"
    return "漏检"
def read(folder):
    assert (folder/"lite10.tsv").read_bytes()==(D/"lite10.tsv").read_bytes()
    return {index(t):t for t in csv.DictReader((folder/"tasks.csv").open()) if t["group"].startswith("trace-")}
sets=[read(folder) for folder in folders]
assert len(sets[0])==20 and set(sets[0])==set(sets[1])==set(sets[2])
rows=[]
for k in sets[0]:
    row=dict(group=k[0],repo=k[1],spec=k[2])
    for i,s in enumerate(sets,1):
        t=s[k]
        row["status"+str(i)]=status(t)
        for z in ("faithful","detect","false_alarm","edge"):
            row[z+str(i)]=t[z]
        row["tokens"+str(i)]=int(t["input"])+int(t["output"])
    rows.append(row)
with (D/"paired.csv").open("w") as f:
    w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
for g in ["trace-gold","trace-mutant",None]:
    batch=[r for r in rows if not g or r["group"]==g]
    common=[r for r in batch if all(r["edge"+str(i)] for i in range(1,4))]
    print(g,"common edges",len(common),[round(mean(float(r["edge"+str(i)]) for r in common),3) for i in range(1,4)])
    for z in ("faithful","detect","false_alarm","tokens"):
        print(z,[sum(int(r[z+str(i)]) for r in batch) for i in range(1,4)])
        if z!="tokens":
            for prev in ("1","2"):
                print("3 minus "+prev,Counter(int(r[z+"3"])-int(r[z+prev]) for r in batch))
for g,repo,spec in sets[0]:
    if g=="trace-gold":
        print("|"+repo.split("__")[1]+" "+spec+"|"+"|".join(" → ".join(status(s[mode,repo,spec]) for s in sets) for mode in ("trace-gold","trace-mutant"))+"|")
