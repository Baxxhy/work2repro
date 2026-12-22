"""Paired changes from the prior published SpecTrace results. No imputation of missing edges."""
from collections import Counter
import csv
from pathlib import Path
from statistics import mean
from verify import data, D

prev = D.parent/"20261222-234628-SpecTrace双参考十题"
assert (D/"lite10.tsv").read_bytes()==(prev/"lite10.tsv").read_bytes()
key = lambda t: (t["group"],t["repo"],t["spec"])
old = {key(t):t for t in csv.DictReader((prev/"tasks.csv").open()) if t["group"].startswith("trace-")}
assert len(old)==20
cost = lambda r:int(r["input"])+int(r["output"])
changes=[]
for t in data("tasks"):
    a=old[key(t)]
    diff=dict(group=t["group"], repo=t["repo"], spec=t["spec"])
    for name in ["faithful","detect","false_alarm"]:
        diff[name]=int(t[name])-int(a[name])
    both=t["edge"] and a["edge"]
    diff["edge_delta"]=round(float(t["edge"])-float(a["edge"]),5) if both else ""
    diff["token_delta"]=cost(t)-cost(a)
    def rows(name):return [r for r in data(name) if key(r)==key(t)]
    diff["properties"]=len(rows("properties"))
    first,last={},{}
    for w in rows("witness"):
        first.setdefault(w["property"],w["missing"])
        if w["selected"]=="True":last[w["property"]]=w["missing"]
    diff["initial"]=sum(not v for v in first.values())
    diff["final"]=sum(not v for v in last.values())
    diff["recovered"]=sum(bool(first[p]) and not v for p,v in last.items())
    diff["lost"]=sum(not first[p] and bool(v) for p,v in last.items())
    diff["excluded"]=sum(bool(p["excluded"]) for p in rows("properties"))
    diff["executed"]=sum(int(p["final_executed"]) for p in rows("properties"))
    diff["repaired"]=sum(p["accepted"]=="True" for p in rows("properties"))
    edits=rows("edits")
    diff["edits"]=len(edits)
    for label in ("weak","strong","unknown","unexecuted","kill","accept"):
        diff[label]=sum(e["before"]==label for e in edits)
    diff["final_kill"]=sum(e["after"]=="kill" for e in edits)
    changes.append(diff)
with (D/"paired.csv").open("w") as f:
    w=csv.DictWriter(f,lineterminator="\n",fieldnames=list(changes[0]))
    w.writeheader()
    w.writerows(changes)
for group in ("trace-gold","trace-mutant",None):
    g=[r for r in changes if not group or r["group"]==group]
    print(group,len(g),{k:sum(t[k] for t in g) for k in g[0] if k not in ("group","repo","spec","edge_delta")})
    for k in ("faithful","detect","false_alarm"):print(k,Counter(r[k] for r in g))
    edges=[a["edge_delta"] for a in g if a["edge_delta"]!=""]
    if edges:print("common edges",len(edges),mean(edges))

def result(r):
    if not r["sha256"]:return "缺失"
    if int(r["faithful"]):return "忠实"
    if int(r["false_alarm"]):return "误报" + ("且检出" if int(r["detect"]) else "")
    if r["gold"] in ("infra_error","broken"):return "损坏"
    return "漏检"
def index(rows):return {(r["group"],r["repo"]):r for r in rows}
old=index(csv.DictReader((D.parent/"20261222-234628-SpecTrace双参考十题"/"tasks.csv").open()))
new=index(data("tasks"))
rows=["|项目|Gold 上版 → 本版|Violating 上版 → 本版|","|---|---|---|"]
for iid in (D/"lite10.tsv").read_text().splitlines():
 repo=iid.split(".")[0]
 row=[repo.split("__")[1]+" "+iid.split()[1]]
 for group in ("trace-gold","trace-mutant"):
    key=group,repo
    row.append(result(old[key])+" → "+result(new[key]))
 rows.append("|"+"|".join(row)+"|")
print("\n".join(rows))

for g in ["trace-gold","trace-mutant",None]:
 keys=[key for key,t in new.items() if t["sha256"] and (not g or key[0]==g)]
 print(g,len(keys),"same submission subset",[(z,sum(int(old[k][z]) for k in keys),sum(int(new[k][z]) for k in keys)) for z in ("faithful","detect","false_alarm")])
 print("old/new with edges",[(k[1],old[k]['edge'],new[k]['edge']) for k in keys])
print("trigger",Counter((r['state'],r['kind']) for r in data("arms")))
