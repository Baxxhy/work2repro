"""Recompute all published rates and stage counts from the redacted tables."""
import csv, json, math, statistics, hashlib
from pathlib import Path
from collections import Counter
D=Path(__file__).resolve().parent

def data(name):
    with (D/(name+".csv")).open() as f:return list(csv.DictReader(f))
def same(x,y):
    assert math.isclose(x,y,abs_tol=1e-7),(x,y)
def check():
    tasks=data("tasks")
    assert len(tasks)==40
    expected={(i.split(".")[0],s) for i,s in [line.split() for line in (D/"lite10.tsv").read_text().splitlines()]}
    assert len(expected)==10
    lines=[]
    for group in ["ordinary-gold","trace-gold","ordinary-mutant","trace-mutant"]:
        summary=json.loads((D/(group+".json")).read_text())
        def subset(name):return [t for t in data(name) if t["group"]==group]
        g=subset("tasks")
        calls=subset("calls")
        assert {(t["repo"],t["spec"]) for t in g}==expected and len(g)==10
        for t in g:
            for key in ("input","output","cached"):
                assert int(t[key])==sum(int(c[key] or 0) for c in calls if c["repo"]==t["repo"])
            arms=[r for r in subset("arms") if r["repo"]==t["repo"]]
            if t["sha256"]:
                for state in ("gold","mutant"):
                    assert [r["kind"] for r in arms if r["state"]==state]==[t[state]]
                assert 1<=sum(r["state"]=="control" for r in arms)<=3
            else:assert not arms
        def total(key):return sum(int(r[key]) for r in g)
        for a,b in [("faithful","sound_cert_rate"),("detect","detection_rate")]:same(total(a)/10,summary[b])
        same(total("false_alarm")/10,summary["unsound_certs"]["unsound_cert_rate"])
        edges=[float(t["edge"]) for t in g if t["edge"]]
        same(statistics.mean(edges),summary["edge_depth"]["mean"])
        assert len(edges)==summary["edge_depth"]["n"]
        lines.append(dict(group=group,faithful=total("faithful"),detected=total("detect"),false_alarm=total("false_alarm"),
            edge_n=len(edges),edge_mean=round(statistics.mean(edges),5),arms=len(subset("arms")),calls=len(calls),
            unconfirmed=sum(c["confirmed"]!="True" for c in calls),unknown_usage=sum(not c["input"] for c in calls),
            input=total("input"),cached=total("cached"),output=total("output"),tokens=total("input")+total("output"),
            draft_tokens=sum(int(c["input"] or 0)+int(c["output"] or 0) for c in calls if c["draft"]=="True")))
        print(lines[-1])
    for t in data("audit"):
        edits=[e for e in data("edits") if (e["repo"],e["group"])==(t["repo"],t["group"])]
        if t["revised"]=="False":assert len(edits)==int(t["edits"])
    print("witness",Counter((t["group"],not t["missing"]) for t in data("witness") if t["selected"]=="True"))
    print("replay",Counter((e["group"],e["before"],e["after"]) for e in data("edits")))
    with (D/"summary.csv").open("w") as f:
        w=csv.DictWriter(f,lineterminator="\n",fieldnames=list(lines[0]))
        w.writeheader()
        w.writerows(lines)
if __name__=="__main__":check()
