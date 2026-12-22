"""Summarize before/after witness coverage and matched outcomes, including zero-gain cases."""
from verify import data
import statistics as st
import csv
from pathlib import Path
D=Path(__file__).resolve().parent
tasks=data("tasks")
paired=[]
for ref in ("gold","mutant"):
    def arm(method):return {r["repo"]:r for r in tasks if r["group"]==method+"-"+ref}
    a,b=arm("ordinary"),arm("trace")
    for k in a:
        if k not in b:continue
        old,new=a[k],b[k]
        out=dict(ref=ref,repo=k,spec=old["spec"])
        for field in ("faithful","detect","false_alarm"):
            out[field]=int(new[field])-int(old[field])
        x,y=old["edge"],new["edge"]
        out["edge_delta"]=round(float(y)-float(x),3) if x and y else ""
        out["token_delta"]=sum(int(new[f])-int(old[f]) for f in ("input","output"))
        cases=[r for r in data("witness") if r["group"]==new["group"] and r["repo"]==k]
        chosen=[r for r in cases if r["selected"]=="True"]
        if chosen:
            c,=chosen
            initial=min(cases,key=lambda r:(int("".join(filter(str.isdigit,r["version"]))),r["version"].startswith("expanded")))
            def count(r):return len(r["missing"].split())
            out.update(first_missing=count(initial),last_missing=count(c),total_goals=count(c)+len(c["met"].split()),cases=c["n"],expanded=c["version"].startswith("expanded"))
        else:out.update(first_missing="",last_missing="",total_goals="",cases="",expanded="")
        edits=[e for e in data("edits") if e["group"]==new["group"] and e["repo"]==k]
        for field in ("kill","weak","unknown","strong","accept"):
            out[field]=sum(e["before"]==field for e in edits)
        paired.append(out)
    both=[p for p in paired if p["ref"]==ref and p["edge_delta"]!=""]
    if both: print(ref,len(both),"paired edge",st.mean(p["edge_delta"] for p in both))
with (D/"paired.csv").open("w") as f:
    w=csv.DictWriter(f,lineterminator="\n",fieldnames=list(paired[0]))
    w.writeheader()
    w.writerows(paired)
