"""Check the overlap of operational evidence, assertion execution and external scores."""
from collections import Counter
import csv
from verify import data, D

key=lambda r:(r["group"],r["repo"],r["property"])
task=lambda r:key(r)[:2]
props={key(p):p for p in data("properties")}
selected={key(w):w for w in data("witness") if w["selected"]=="True"}
first={}
for r in data("witness"):first.setdefault(key(r),r)
assert set(first)==set(selected)==set(props)
tasks={(r["group"],r["repo"]):r for r in data("tasks")}
execs=Counter(key(r) for r in data("records") if r["final"] in ("pass","reject"))
edits=Counter(key(e) for e in data("edits"))
rows=[]
for k,p in props.items():
    start,end=first[k],selected[k]
    assert execs[k]==int(p["final_executed"])
    rows.append(dict(group=k[0],repo=k[1],property=k[2],channel=p["channel"],initial_gap=start["missing"],last_gap=end["missing"],
                     eligible=p["supported"],executed=execs[k],pairs=edits[k],faithful=tasks[k[:2]]["faithful"]))
with (D/"mechanism.csv").open("w") as f:
    out=csv.DictWriter(f,lineterminator="\n",fieldnames=list(rows[0]))
    out.writeheader()
    out.writerows(rows)
for g in ("trace-gold","trace-mutant",None):
    batch=[r for r in rows if not g or r["group"]==g]
    print(g,len(batch))
    print("initial gap -> selected",Counter((r["initial_gap"],r["last_gap"]) for r in batch))
    print("selected witness / reviewed positive / executed", Counter((not r["last_gap"],r["eligible"],bool(r["executed"])) for r in batch))
    print("with pair / total executions / edits",sum(bool(r["pairs"]) for r in batch),sum(r["executed"] for r in batch),sum(r["pairs"] for r in batch))
    regained=[r for r in batch if r["initial_gap"] and not r["last_gap"]]
    print("new witness / reviewed positive / executed / in faithful task",len(regained),sum(r["eligible"]=="True" for r in regained),sum(bool(r["executed"]) for r in regained),sum(r["faithful"]=="1" for r in regained))
    print("task counts with witness / executed / edits",*(len({task(r) for r in batch if fn(r)}) for fn in (lambda r:not r["last_gap"],lambda r:r["executed"],lambda r:r["pairs"])))
    print("num tasks with complete witness",sum(all(not r["last_gap"] for r in batch if task(r)==k) for k in set(map(task,batch))))
